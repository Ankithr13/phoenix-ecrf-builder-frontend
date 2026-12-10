"""Protocol upload, extraction, draft review, approval.

Every route needs a signed-in user. What they may do comes from the one
permission table; what they may see comes from the scope helpers."""

import os
import re
import tempfile
from pathlib import Path
from typing import Literal

import yaml
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from ecrf import cdash, extraction, foundation, ingest, jobs, notify, pipeline, standards
from ecrf.auth import scope
from ecrf.auth.permissions import CurrentUser, require
from ecrf.checks import run as checks
from ecrf.config import config
from ecrf.extract import get_extractor
from ecrf.schema import (
    DraftECRF,
    ExtractionPlan,
    FieldDef,
    FieldType,
    ShowIf,
    Source,
    Status,
    VisitForm,
)
from ecrf.storage import db
from ecrf.storage.models import (
    ECRFVersion,
    ExtractionJob,
    FieldComment,
    FormFieldHistory,
    Protocol,
    User,
    utcnow,
)

router = APIRouter(prefix="/api/protocols", tags=["protocols"])

SAMPLE_PDF = config.data_dir / "sample" / "PHX-401-201_protocol.pdf"


def _doc_from_protocol(p: Protocol) -> ingest.Document:
    """Kept for callers that still import it; see extraction.py."""
    return extraction.document_from_protocol(p)


# ----------------------------------------------------------------- list

@router.get("/library/cdash")
def cdash_library(cu: CurrentUser = Depends(require("form.edit"))):
    """Every code in the library, for choosing one by name on the Review page."""
    return [{"cdash": e.get("cdash"), "name": e["name"], "domain": dom}
            for dom, d in cdash.library().items() for e in d["fields"] if e.get("cdash")]


@router.get("/library/lab-ranges")
def lab_ranges(cu: CurrentUser = Depends(require("form.edit"))):
    """Suggestions a builder can choose to use, each with its source. Nothing
    from this table is ever applied to a field automatically."""
    with open(config.data_dir / "lab_reference_ranges.yaml") as f:
        return yaml.safe_load(f)["analytes"]


@router.get("")
def list_protocols(cu: CurrentUser = Depends(require("protocol.view")),
                   s: Session = Depends(db.get_session)):
    rows = s.scalars(scope.visible_protocols(cu).order_by(Protocol.uploaded_at.desc())).all()
    latest_jobs = jobs.latest_for(s, [p.id for p in rows])
    out = []
    for p in rows:
        v = db.latest_version(s, p.id)
        out.append({
            "id": p.id, "name": p.name, "filename": p.filename, "pages": p.pages,
            "tokens_estimate": p.tokens_estimate, "uploaded_by": p.uploaded_by,
            "uploaded_at": p.uploaded_at.isoformat(),
            "latest_version": v.version if v else None,
            "state": v.state if v else None,
            "summary": (v.content.get("summary") if v else None),
            "job": (jobs.to_dict(latest_jobs[p.id]) if p.id in latest_jobs else None),
            "plan": _plan_response(p) if p.extraction_plan else None,
            "monitor_review_required": p.monitor_review_required,
            "investigator_signature_required": p.investigator_signature_required,
            "study_locked_at": p.study_locked_at.isoformat() if p.study_locked_at else None,
        })
    return out


# --------------------------------------------------------------- upload

@router.post("/upload")
def upload(file: UploadFile = File(...),
           cu: CurrentUser = Depends(require("protocol.upload")),
           s: Session = Depends(db.get_session)):
    # A plain def on purpose: FastAPI runs it in a worker thread, so copying
    # the file, parsing the PDF and the queries never block the event loop.
    #
    # The name only ever labels the protocol. It is never used as a path.
    original = os.path.basename((file.filename or "").replace("\\", "/"))
    if not original.lower().endswith(".pdf") or original.lower() == ".pdf":
        raise HTTPException(400, "Only PDF protocols are supported in the prototype")

    # By now the server has spooled the body to its own temporary file
    # (memory holds at most 1 MB of it) and knows the size, so an oversized
    # file is refused before it is copied or parsed. The count while copying
    # covers a client that sent no usable size.
    limit = config.max_upload_mb * 1024 * 1024
    too_big = HTTPException(413, f"This PDF is larger than the {config.max_upload_mb} MB upload limit.")
    if file.size is not None and file.size > limit:
        raise too_big

    # The PDF is read from a temporary copy that is always deleted. Only the
    # extracted text is kept: nothing reads the PDF again, and a container's
    # disk is neither persistent nor writable by the app user.
    with tempfile.TemporaryDirectory(prefix="ecrf-upload-") as tmp:
        probe = Path(tmp) / "upload.pdf"
        copied = 0
        with probe.open("wb") as f:
            while chunk := file.file.read(1024 * 1024):
                copied += len(chunk)
                if copied > limit:
                    raise too_big
                f.write(chunk)
        try:
            doc = ingest.load(str(probe))
        except ingest.ScannedPDFError as e:
            raise HTTPException(422, str(e)) from e

    # The same document uploaded twice must not become two protocols that
    # drift apart under review. Match on the hash of the normalised text,
    # so a renamed file still counts as the same protocol.
    existing = s.scalars(select(Protocol).where(
        Protocol.text_hash == doc.hash, Protocol.org_id == cu.org.id)).first()
    if existing:
        return {"id": existing.id, "name": existing.name, "pages": existing.pages,
                "tokens_estimate": existing.tokens_estimate, "already_loaded": True}

    # stored_filename stays empty, as it always has for the bundled sample:
    # no copy of the PDF is stored.
    p = Protocol(
        name=Path(original).stem.replace("_", " "), filename=original,
        text_hash=doc.hash, normalised=doc.text,
        sections=[{"number": x.number, "title": x.title, "page": x.page_start,
                   "start": x.start, "end": x.end} for x in doc.sections],
        pages=doc.pages, tokens_estimate=doc.tokens_estimate,
        uploaded_by=cu.user.email, org_id=cu.org.id,
    )
    s.add(p)
    s.commit()
    return {"id": p.id, "name": p.name, "pages": p.pages,
            "tokens_estimate": p.tokens_estimate, "sections": len(doc.sections),
            "tables": len(doc.tables)}


@router.post("/sample")
def load_sample(cu: CurrentUser = Depends(require("protocol.upload")),
                s: Session = Depends(db.get_session)):
    """Load the bundled synthetic protocol without a file picker."""
    src = SAMPLE_PDF
    if not src.exists():
        raise HTTPException(500, "sample protocol missing; run data/sample/make_sample_protocol.py")
    existing = s.scalars(select(Protocol).where(
        Protocol.filename == src.name, Protocol.org_id == cu.org.id)).first()
    if existing:
        return {"id": existing.id, "name": existing.name, "already_loaded": True}
    doc = ingest.load(str(src))
    p = Protocol(
        name="PHX-401-201 (synthetic sample)", filename=src.name, text_hash=doc.hash,
        normalised=doc.text,
        sections=[{"number": x.number, "title": x.title, "page": x.page_start,
                   "start": x.start, "end": x.end} for x in doc.sections],
        pages=doc.pages, tokens_estimate=doc.tokens_estimate,
        uploaded_by=cu.user.email, org_id=cu.org.id,
    )
    s.add(p)
    s.commit()
    return {"id": p.id, "name": p.name, "already_loaded": False}


# ------------------------------------------------------------- extract

LOCKED = ("Form is locked. Changing a locked form is out of scope for this sprint; "
          "a later sprint will add versioned amendments.")


def _lock_blockers(content: dict) -> dict[str, int]:
    counts = {"draft": 0, "flagged": 0}
    for form in content.get("forms", []):
        for f in form.get("fields", []):
            if f.get("status") in counts:
                counts[f["status"]] += 1
    return counts


def _lock_warnings(content: dict) -> list[dict]:
    """Approved fields a site cannot answer well. None of these block the
    lock, because each can be a deliberate choice, but the reviewer should
    see them before freezing the form."""
    choice_no_list, num_no_range, num_no_unit = [], [], []
    for form in content.get("forms", []):
        for f in form.get("fields", []):
            if f.get("status") != "approved" or f.get("origin") == "foundation":
                continue
            tag = f"{form['visit']}: {f['name']}"
            if f.get("type") == "choice" and not f.get("choices"):
                choice_no_list.append(tag)
            if f.get("type") in ("integer", "decimal"):
                if f.get("min") is None or f.get("max") is None:
                    num_no_range.append(tag)
                if not f.get("unit"):
                    num_no_unit.append(tag)
    out = []
    if choice_no_list:
        out.append({"kind": "choice_without_choices", "count": len(choice_no_list), "fields": choice_no_list,
                    "text": "choice fields with no answer list; the site will get a free-text box"})
    if num_no_range:
        out.append({"kind": "numeric_without_range", "count": len(num_no_range), "fields": num_no_range,
                    "text": "numeric fields with no min or max; any number will be accepted"})
    if num_no_unit:
        out.append({"kind": "numeric_without_unit", "count": len(num_no_unit), "fields": num_no_unit,
                    "text": "numeric fields with no unit; sites may record in different units"})
    return out


def _reviewed(v: ECRFVersion) -> bool:
    """Has a human touched this version? A review always writes a version
    whose note is not the extraction note, and approval is only ever set by
    a person."""
    if not (v.note or "").startswith("initial extraction"):
        return True
    return any(f.get("status") == "approved"
               for form in v.content.get("forms", []) for f in form.get("fields", []))


def _guard_extract(s: Session, protocol_id: int, force: bool) -> None:
    latest = db.latest_version(s, protocol_id)
    if latest and latest.state == "locked":
        raise HTTPException(409, LOCKED)
    if latest and not force and _reviewed(latest):
        # Extraction writes a fresh draft with every status reset, so running
        # it on a reviewed protocol throws the review away. That happened
        # once for real before this check existed.
        raise HTTPException(
            409, f"Version {latest.version} of this protocol has been reviewed. Extracting "
                 f"again would start a new draft and none of the approvals or edits would "
                 f"carry over. Add ?force=true to do it anyway; the reviewed version is "
                 f"kept and a new version is created.")


def _replaces_draft(s: Session, protocol_id: int) -> bool:
    """True when this extraction supersedes a draft nobody has reviewed. It
    is allowed without force, and the response says so."""
    latest = db.latest_version(s, protocol_id)
    return latest is not None and not _reviewed(latest)


def _plan_response(p: Protocol) -> dict:
    plan = p.extraction_plan or {}
    return {"visits": plan.get("visits", []), "forms": plan.get("forms", []),
            "confirmed": bool(plan.get("confirmed")), "usage": plan.get("usage"),
            "strategy": config.extract_strategy,
            "estimated_calls": pipeline.estimated_calls(
                ExtractionPlan(visits=plan.get("visits", []), forms=plan.get("forms", []))) if plan else 0}


@router.post("/{protocol_id}/extract")
def extract(protocol_id: int, backend: str | None = None, refresh: bool = False, force: bool = False,
            cu: CurrentUser = Depends(require("protocol.extract")),
            s: Session = Depends(db.get_session)):
    """Both passes in one go, no human step. The two-step route below is what
    the UI uses; this one serves the job queue, the mock and the tests.
    Queue mode (production): store a job and return 202 at once; the
    worker runs it. Poll GET /api/jobs/{job_id}.
    Inline mode (local dev, tests): run now and return the result.
    A protocol already extracted with the same model and settings reuses
    that result for free; pass ?refresh=true to pay for a fresh run.
    Once a version has been reviewed, extracting again returns 409 unless
    ?force=true is passed, which also skips both caches."""
    p = scope.protocol_or_404(s, cu, protocol_id)
    _guard_extract(s, protocol_id, force)
    replaced = _replaces_draft(s, protocol_id)
    if config.extract_mode == "queue":
        j = jobs.enqueue(s, p.id, cu.user.email, backend, refresh=refresh or force)
        s.commit()
        return JSONResponse(status_code=202, content={"job": jobs.to_dict(j), "replaced_draft": replaced})
    try:
        v, draft = extraction.run_extraction(s, p, cu.user.email, backend=backend,
                                             refresh=refresh or force)
    except db.FormLocked:
        raise
    except Exception as e:  # surface provider errors plainly
        raise HTTPException(502, f"extraction failed: {type(e).__name__}: {e}") from e
    s.commit()
    return {"version": v.version, "summary": draft.summary, "replaced_draft": replaced}


@router.get("/{protocol_id}/jobs")
def protocol_jobs(protocol_id: int, limit: int = 10,
                  cu: CurrentUser = Depends(require("protocol.view")),
                  s: Session = Depends(db.get_session)):
    scope.protocol_or_404(s, cu, protocol_id)
    rows = s.scalars(select(ExtractionJob).where(ExtractionJob.protocol_id == protocol_id)
                     .order_by(ExtractionJob.id.desc()).limit(min(limit, 50))).all()
    return [jobs.to_dict(j) for j in rows]


# ------------------------------------------------- two-step extraction

@router.post("/{protocol_id}/extract/visits")
def extract_visits(protocol_id: int, backend: str | None = None, force: bool = False,
                   cu: CurrentUser = Depends(require("protocol.extract")),
                   s: Session = Depends(db.get_session)):
    """Pass one only. The proposed visit list is stored on the protocol for
    a person to correct before any per-visit call is paid for."""
    p = scope.protocol_or_404(s, cu, protocol_id)
    _guard_extract(s, protocol_id, force)
    doc = _doc_from_protocol(p)
    ex = get_extractor(backend)
    ex.begin_run(doc.hash, force=force)
    try:
        plan = pipeline.plan(doc, ex)
    except Exception as e:
        raise HTTPException(502, f"extraction failed: {type(e).__name__}: {e}") from e
    p.extraction_plan = {**plan.model_dump(), "confirmed": False, "usage": ex.usage.summary(),
                         "backend": ex.name, "model": ex.model}
    s.commit()
    return _plan_response(p)


class VisitsRequest(BaseModel):
    visits: list[str]
    # Old name -> new name for visits renamed on the Visits page, so their
    # form assignments follow them. A visit absent from this map and from
    # the saved list is new.
    renamed: dict[str, str] = {}


@router.get("/{protocol_id}/visits")
def get_visits(protocol_id: int, cu: CurrentUser = Depends(require("protocol.view")),
               s: Session = Depends(db.get_session)):
    return _plan_response(scope.protocol_or_404(s, cu, protocol_id))


@router.put("/{protocol_id}/visits")
def put_visits(protocol_id: int, body: VisitsRequest,
               cu: CurrentUser = Depends(require("protocol.extract")),
               s: Session = Depends(db.get_session)):
    """Save the corrected visit list. A renamed visit keeps its forms under
    the new name. Forms keep only the visits that still exist; a form left
    with none is dropped. A new visit has no form yet, so per_form extracts
    it with its own call."""
    p = scope.protocol_or_404(s, cu, protocol_id)
    _guard_extract(s, protocol_id, force=True)
    visits = [v.strip() for v in body.visits if v.strip()]
    if foundation.VISIT in visits:
        raise HTTPException(422, f"{foundation.VISIT} is added to every protocol automatically")
    if len(set(visits)) != len(visits):
        raise HTTPException(422, "visit names must be unique")
    if not visits:
        raise HTTPException(422, "at least one visit is needed")
    plan = dict(p.extraction_plan or {})
    forms = []
    renamed = {old.strip(): new.strip() for old, new in body.renamed.items()}
    for f in plan.get("forms", []):
        moved = [renamed.get(v, v) for v in f.get("visits", [])]
        kept = [v for v in visits if v in moved]
        if kept:
            forms.append({"name": f["name"], "visits": kept})
    plan.update({"visits": visits, "forms": forms, "confirmed": True})
    p.extraction_plan = plan
    s.commit()
    return _plan_response(p)


@router.post("/{protocol_id}/extract/fields")
def extract_fields(protocol_id: int, backend: str | None = None, force: bool = False,
                   cu: CurrentUser = Depends(require("protocol.extract")),
                   s: Session = Depends(db.get_session)):
    """Pass two on the confirmed visit list, then verification, enrichment
    and a new version. Usage from pass one is folded into the summary so
    calls = visits + 1 still reads correctly.
    Queue mode (production): store a job and return 202 at once; the worker
    makes the per-visit calls, which take minutes on a real protocol. Poll
    GET /api/jobs/{job_id}. Inline mode (local dev, tests): run now."""
    p = scope.protocol_or_404(s, cu, protocol_id)
    _guard_extract(s, protocol_id, force)
    replaced = _replaces_draft(s, protocol_id)
    if not p.extraction_plan or not p.extraction_plan.get("visits"):
        raise HTTPException(409, "Extract the visits first")
    if config.extract_mode == "queue":
        j = jobs.enqueue(s, p.id, cu.user.email, backend, refresh=force, kind="fields")
        s.commit()
        return JSONResponse(status_code=202, content={"job": jobs.to_dict(j), "replaced_draft": replaced})
    try:
        draft, note = extraction.compute_fields(_doc_from_protocol(p), dict(p.extraction_plan),
                                                protocol_id, backend=backend, refresh=force)
    except Exception as e:
        raise HTTPException(502, f"extraction failed: {type(e).__name__}: {e}") from e
    v = extraction.save_result(s, p, draft, note, cu.user.email, backend=backend)
    s.commit()
    return {"version": v.version, "summary": draft.summary, "replaced_draft": replaced}


# --------------------------------------------------------------- draft

@router.get("/{protocol_id}/draft")
def get_draft(protocol_id: int,
              cu: CurrentUser = Depends(require("protocol.view")),
              s: Session = Depends(db.get_session)):
    p = scope.protocol_or_404(s, cu, protocol_id)
    v = db.latest_version(s, protocol_id)
    if not v:
        return {"protocol": {"id": p.id, "name": p.name}, "version": None, "draft": None,
                "plan": _plan_response(p) if p.extraction_plan else None}
    draft = DraftECRF.model_validate(v.content)
    sugg = {f.visit: cdash.suggestions(f) for f in draft.forms}
    return {
        "protocol": {"id": p.id, "name": p.name, "pages": p.pages,
                     "tokens_estimate": p.tokens_estimate, "hash": p.text_hash[:12]},
        "version": v.version, "created_by": v.created_by, "created_at": v.created_at.isoformat(),
        "note": v.note, "draft": draft.model_dump(), "library_suggestions": sugg,
        "state": v.state, "locked_by": v.locked_by,
        "locked_at": v.locked_at.isoformat() if v.locked_at else None,
        "lock_blockers": _lock_blockers(v.content),
        "lock_warnings": _lock_warnings(v.content),
        "monitor_review_required": p.monitor_review_required,
        "investigator_signature_required": p.investigator_signature_required,
        "study_locked_at": p.study_locked_at.isoformat() if p.study_locked_at else None,
        "approver": _person(s.get(User, p.form_approver_id)) if p.form_approver_id else None,
    }


@router.get("/{protocol_id}/versions")
def versions(protocol_id: int,
             cu: CurrentUser = Depends(require("protocol.view")),
             s: Session = Depends(db.get_session)):
    scope.protocol_or_404(s, cu, protocol_id)
    rows = s.scalars(select(ECRFVersion).where(ECRFVersion.protocol_id == protocol_id)
                     .order_by(ECRFVersion.version)).all()
    return [{"version": r.version, "created_by": r.created_by,
             "created_at": r.created_at.isoformat(), "note": r.note,
             "summary": r.content.get("summary")} for r in rows]


@router.get("/{protocol_id}/section/{number}")
def section_text(protocol_id: int, number: str,
                 cu: CurrentUser = Depends(require("protocol.view")),
                 s: Session = Depends(db.get_session)):
    """Lets the reviewer read the cited section without opening the PDF.

    Three ways to find it, because models cite sections three ways: the
    number ("7.3.2"), the heading ("Schedule of Events"), or a phrase that
    is not a heading at all. Section detection also misses headings on
    some protocols, so a title or phrase falls back to a text search and
    returns the passage around the first hit, labelled as such."""
    p = scope.protocol_or_404(s, cu, protocol_id)
    want = number.strip()
    for sec in p.sections:
        if sec["number"] == want:
            return {"number": want, "title": sec["title"], "page": sec["page"],
                    "text": p.normalised[sec["start"]:sec["end"]], "located_by": "number"}
    low = want.lower()
    if len(low) >= 4:
        for sec in p.sections:
            title = (sec.get("title") or "").lower()
            if title and (low in title or title in low):
                return {"number": sec["number"], "title": sec["title"], "page": sec["page"],
                        "text": p.normalised[sec["start"]:sec["end"]], "located_by": "title"}
        # Whitespace-insensitive: the protocol breaks lines where the model's
        # citation has a space.
        pat = re.compile(r"\s+".join(re.escape(w) for w in low.split()), re.IGNORECASE)
        m = pat.search(p.normalised)
        if m:
            i = m.start()
            start, end = max(0, i - 200), min(len(p.normalised), i + 1800)
            return {"number": want, "title": want, "page": None,
                    "text": p.normalised[start:end], "located_by": "text"}
    raise HTTPException(404, "section not found")


# ------------------------------------------------------------- approve

class FieldChange(BaseModel):
    """One reviewer edit. `name` identifies the field; everything else is
    optional and only what is sent is changed. Renaming goes through
    `new_name` so the identifier and the edit cannot be confused."""
    visit: str
    name: str
    status: Status | None = None
    new_name: str | None = None
    type: FieldType | None = None
    unit: str | None = None
    min: float | None = None
    max: float | None = None
    required: bool | None = None
    repeats: int | None = None
    choices: list[str] | None = None
    # Stored as a comment on the field.
    reviewer_note: str | None = None
    collected: bool | None = None
    cdash: str | None = None
    allow_not_done: bool | None = None
    allow_not_applicable: bool | None = None
    allow_unknown: bool | None = None
    sdv: bool | None = None
    # An empty field_id clears the condition.
    show_if: ShowIf | None = None


# Reviewer-editable attributes, applied in this order.
_EDITABLE = ("type", "unit", "min", "max", "required", "repeats", "choices",
             "allow_not_done", "allow_not_applicable", "allow_unknown", "sdv")
# The ones a reviewer may clear by sending null. An attribute left out of
# the change is not touched; one sent as null is removed.
_CLEARABLE = ("unit", "min", "max", "choices")
# What a designated approver without the builder's permission may send.
_DECISION_ONLY = {"visit", "name", "status", "reviewer_note"}
DECISIONS = ("approved", "rejected")
# Foundation fields are fixed: later checks bind to them.
_FOUNDATION_FIXED = ("new_name", "type")


def _text(value) -> str | None:
    if value is None:
        return None
    return ", ".join(str(x) for x in value) if isinstance(value, list) else str(value)


def _library_entry(code: str) -> tuple[str, dict] | None:
    for dom, d in cdash.library().items():
        for entry in d["fields"]:
            if entry.get("cdash") == code:
                return dom, entry
    return None





@router.get("/{protocol_id}/standards")
def standards_check(protocol_id: int, cu: CurrentUser = Depends(require("protocol.view")),
                    s: Session = Depends(db.get_session)):
    """The latest version of the form, draft or locked, checked against
    Phoenix's Completion Guidelines and CRF library. Read only."""
    scope.protocol_or_404(s, cu, protocol_id)
    v = db.latest_version(s, protocol_id)
    if not v:
        raise HTTPException(409, "Extract the form first")
    return {"version": v.version, "state": v.state, **standards.check(DraftECRF.model_validate(v.content))}


class ReviewRequest(BaseModel):
    changes: list[FieldChange]
    note: str | None = None
    action: Literal["save", "approve_all_remaining", "approve_suggested"] = "save"
    # approve_suggested takes library values by default; guessed ranges only
    # when the reviewer asks for them explicitly.
    include_guesses: bool = False


def _person(u: User | None) -> dict | None:
    return {"id": u.id, "name": u.name, "email": u.email, "role": u.role} if u else None


def _may_decide(p: Protocol, cu: CurrentUser) -> bool:
    """With an approver named, only they approve or reject. Without one, any
    form builder does, as before."""
    if p.form_approver_id is not None:
        return p.form_approver_id == cu.user.id
    return cu.can("form.edit")


def _only_approver(s: Session, p: Protocol) -> str:
    u = s.get(User, p.form_approver_id) if p.form_approver_id else None
    who = u.name if u else "the named approver"
    return f"Only {who} approves or rejects fields on this form. You can edit, flag and comment."


def _show_if_text(v: ShowIf | None, names: dict[str, str]) -> str | None:
    return f"when {names.get(v.field_id, v.field_id)} is {v.equals}" if v else None


def _check_show_if(draft: DraftECRF, fld: FieldDef, cond: ShowIf) -> None:
    """The controlling field is on the form, at this visit or another, is a
    choice or a yes/no, and the answer is one it can actually take."""
    ctrl = next((f for form in draft.forms for f in form.fields if f.field_id == cond.field_id), None)
    if ctrl is None or ctrl.field_id == fld.field_id:
        raise HTTPException(422, f"{fld.name}: show it depending on another field on the form")
    if ctrl.type not in ("choice", "boolean"):
        raise HTTPException(422, f"{fld.name}: only a choice or yes/no field can control what is shown")
    allowed = ["Yes", "No"] if ctrl.type == "boolean" else (ctrl.choices or [])
    if cond.equals not in allowed:
        raise HTTPException(422, f"{fld.name}: {ctrl.name} has no answer {cond.equals!r}")
    if ctrl.status == "rejected":
        raise HTTPException(422, f"{fld.name}: {ctrl.name} is rejected, so it cannot control what is shown")
    # Each field has at most one condition, so following the chain from the
    # controlling field either ends or comes back here. A loop of any length
    # (A on B, B on C, C on A) would leave every field in it hidden for good.
    by_id = {f.field_id: f for form in draft.forms for f in form.fields}
    seen: set[str] = set()
    step = ctrl
    while step is not None and step.show_if is not None and step.field_id not in seen:
        seen.add(step.field_id)
        if step.show_if.field_id == fld.field_id:
            raise HTTPException(422, f"{fld.name} cannot depend on {ctrl.name}: {ctrl.name} already depends, "
                                     f"directly or through other fields, on {fld.name}")
        step = by_id.get(step.show_if.field_id)


def _check_dependents(draft: DraftECRF, changed: set[str]) -> None:
    """A field whose type, choices or status changed in this review must still
    be able to give the answer that shows each field depending on it. The
    condition binds to the field's id, so renaming it is safe. Rejecting it is
    refused rather than quietly dropping the condition, which would make the
    dependent field always shown and always required; the reviewer clears the
    condition, or rejects the dependent fields too, in the same save."""
    by_id = {f.field_id: (form.visit, f) for form in draft.forms for f in form.fields}
    broken: dict[str, list[str]] = {}
    for visit, dep in by_id.values():
        if dep.show_if is None or dep.show_if.field_id not in changed or dep.status == "rejected":
            continue
        ctrl = by_id[dep.show_if.field_id][1]
        allowed = ["Yes", "No"] if ctrl.type == "boolean" else (ctrl.choices or []) if ctrl.type == "choice" else []
        if ctrl.status == "rejected" or dep.show_if.equals not in allowed:
            broken.setdefault(ctrl.field_id, []).append(f"{dep.name} ({visit})")
    for ctrl_id, deps in broken.items():
        ctrl = by_id[ctrl_id][1]
        raise HTTPException(422, f"{ctrl.name} controls when {', '.join(deps)} "
                                 f"{'is' if len(deps) == 1 else 'are'} shown. Change or clear "
                                 f"{'that condition' if len(deps) == 1 else 'those conditions'} first, "
                                 f"or reject {'that field' if len(deps) == 1 else 'those fields'} too.")


@router.post("/{protocol_id}/review")
def review(protocol_id: int, body: ReviewRequest,
           cu: CurrentUser = Depends(require("form.edit", "protocol.lock")),
           s: Session = Depends(db.get_session)):
    """Apply reviewer edits and write a NEW version. Never updates in place.

    The builder edits; approving and rejecting belong to the named approver
    when there is one. An approver who is not a builder sends decisions and
    reasons only."""
    p = scope.protocol_or_404(s, cu, protocol_id)
    builder = cu.can("form.edit")
    may_decide = _may_decide(p, cu)
    if not builder and not may_decide:
        raise HTTPException(403, f"Your role ({cu.role}) cannot do this")
    if body.action != "save" and not may_decide:
        raise HTTPException(403, _only_approver(s, p))
    v = db.latest_version(s, protocol_id)
    if not v:
        raise HTTPException(404, "no draft to review")
    if v.state == "locked":
        raise HTTPException(409, LOCKED)
    draft = DraftECRF.model_validate(v.content)

    by_key = {(f.visit, fld.name): fld for f in draft.forms for fld in f.fields}
    names = {fld.field_id: fld.name for f in draft.forms for fld in f.fields}
    applied = 0
    # The reason given on the field being changed, used for every attribute it changes.
    why: dict[str, str | None] = {"now": None}
    # (field_id, attribute, old, new, reason), written once the version exists.
    moved: list[tuple[str, str, str | None, str | None, str | None]] = []
    notes: list[tuple[str, str]] = []
    # Fields whose type, choices or rejection may break a condition on another field.
    controllers_changed: set[str] = set()

    def record(fld, attr: str, old, new, reason: str | None = None) -> None:
        if _text(old) != _text(new):
            moved.append((fld.field_id, attr, _text(old), _text(new), reason or why["now"] or body.note))

    for ch in body.changes:
        fld = by_key.get((ch.visit, ch.name))
        if not fld:
            continue
        why["now"] = (ch.reviewer_note or "").strip() or None
        if not builder:
            # Every attribute sent counts, null included: null clears a unit,
            # range or choice list, which is an edit like any other.
            if ch.model_fields_set - _DECISION_ONLY:
                raise HTTPException(403, "Only the form builder edits fields. You can approve, reject and comment.")
        deciding = ch.status is not None and ch.status != fld.status and (
            ch.status in DECISIONS or fld.status in DECISIONS)
        if deciding and not may_decide:
            raise HTTPException(403, _only_approver(s, p))
        if ch.repeats is not None and ch.repeats < 1:
            raise HTTPException(422, f"{ch.name}: repeats must be at least 1")
        if fld.origin == "foundation":
            if ch.status == "rejected":
                raise HTTPException(422, f"{ch.name} is a foundation field and cannot be removed")
            if any(getattr(ch, a) is not None and getattr(ch, a) != getattr(fld, "name" if a == "new_name" else a)
                   for a in _FOUNDATION_FIXED):
                raise HTTPException(422, f"{ch.name} is a foundation field; its name and type are fixed")
        if ch.collected is not None and ch.collected != fld.collected:
            if fld.origin != "foundation" or fld.name not in foundation.OPTIONAL:
                raise HTTPException(422, f"Only {' and '.join(foundation.OPTIONAL)} can be marked as not collected")
            record(fld, "collected", fld.collected, ch.collected)
            fld.collected = ch.collected
        if ch.cdash is not None and ch.cdash != fld.cdash:
            hit = _library_entry(ch.cdash)
            if hit is None:
                raise HTTPException(422, f"{ch.cdash} is not a code in the CDASH library")
            record(fld, "cdash", fld.cdash, ch.cdash)
            fld.domain, fld.cdash = hit[0], ch.cdash
        edited = []
        for attr in _EDITABLE:
            if attr not in ch.model_fields_set:
                continue
            val = getattr(ch, attr)
            if val is None and attr not in _CLEARABLE:
                continue
            if attr == "unit" and val is not None and not val.strip():
                val = None
            if attr == "choices" and val is not None:
                val = [c.strip() for c in val if c.strip()] or None
            record(fld, attr, getattr(fld, attr), val)
            setattr(fld, attr, val)
            edited.append(attr)
        if "type" in edited or "choices" in edited:
            controllers_changed.add(fld.field_id)
        # A field on its way off the form is never collected, so it does not
        # need a collectable definition: rejecting a choice field the model
        # left without choices must work, or it blocks the lock for good.
        rejecting = (ch.status if ch.status is not None else fld.status) == "rejected"
        if not rejecting and fld.min is not None and fld.max is not None and fld.min > fld.max:
            raise HTTPException(422, f"{ch.name}: min {fld.min} is above max {fld.max}")
        if not rejecting and fld.type == "choice" and not fld.choices:
            raise HTTPException(422, f"{ch.name}: a choice field needs at least one choice")
        if ch.show_if is not None:
            cond = ch.show_if if ch.show_if.field_id else None
            if cond is not None:
                _check_show_if(draft, fld, cond)
            if cond != fld.show_if:
                record(fld, "show_if", _show_if_text(fld.show_if, names), _show_if_text(cond, names))
                fld.show_if = cond
        new_name = (ch.new_name or "").strip()
        if new_name and new_name != fld.name:
            if (ch.visit, new_name) in by_key:
                raise HTTPException(422, f"{ch.visit} already has a field called {new_name}")
            record(fld, "name", fld.name, new_name)
            del by_key[(ch.visit, fld.name)]
            fld.name = new_name
            by_key[(ch.visit, new_name)] = fld
        # A reviewer's value replaces a suggestion, so the label comes off.
        if edited and fld.suggested:
            fld.suggested = [a for a in fld.suggested if a not in edited]
            if not fld.suggested:
                fld.suggested_from = None
        if ch.status is not None:
            if ch.status == "rejected" and fld.status != "rejected":
                controllers_changed.add(fld.field_id)
            record(fld, "status", fld.status, ch.status)
            fld.status = ch.status
        if ch.status == "approved":
            fld.issue = "none"
        if ch.reviewer_note and ch.reviewer_note.strip():
            notes.append((fld.field_id, ch.reviewer_note.strip()))
        applied += 1
    # Checked once every change is in, so rejecting a field and the fields
    # that depend on it in the same save is allowed.
    _check_dependents(draft, controllers_changed)

    if body.action == "approve_all_remaining":
        for fld in by_key.values():
            if fld.status == "draft":
                record(fld, "status", "draft", "approved", "approve all remaining")
                fld.status = "approved"
    if body.action == "approve_suggested":
        # Flagged only because the protocol was silent on something the
        # library has a standard answer for. One click is still a sign-off:
        # the reviewer chose to accept the library's values.
        for fld in by_key.values():
            if fld.status != "flagged" or fld.issue != "missing" or not fld.suggested:
                continue
            if fld.suggested_from == "heuristic" and not body.include_guesses:
                continue
            record(fld, "status", "flagged", "approved", f"accepted {fld.suggested_from} suggestion")
            fld.status, fld.issue = "approved", "none"
            applied += 1

    draft.version = v.version + 1
    nv = db.save_version(s, p, draft.model_dump(), cu.user.email,
                         note=body.note or f"review: {applied} change(s)")
    for field_id, attr, old, new, reason in moved:
        s.add(FormFieldHistory(protocol_id=p.id, version=nv.version, field_id=field_id, attribute=attr,
                               old_value=old, new_value=new, by=cu.user.email, reason=reason))
    for field_id, note in notes:
        s.add(FieldComment(protocol_id=p.id, version=nv.version, field_id=field_id, author=cu.user.email, body=note))
    s.commit()
    return {"version": nv.version, "applied": applied}


# ------------------------------------------------------------ approver

APPROVER_ROLES = ("builder", "data_manager")


class ApproverRequest(BaseModel):
    user_id: int | None = None


@router.get("/{protocol_id}/approver")
def get_approver(protocol_id: int, cu: CurrentUser = Depends(require("protocol.view")),
                 s: Session = Depends(db.get_session)):
    """Who approves or rejects fields, and who could. Sponsor side only."""
    scope.require_sponsor_side(cu)
    p = scope.protocol_or_404(s, cu, protocol_id)
    people = s.scalars(select(User).where(User.org_id == p.org_id, User.role.in_(APPROVER_ROLES),
                                          User.is_active.is_(True)).order_by(User.name))
    return {"approver": _person(s.get(User, p.form_approver_id)) if p.form_approver_id else None,
            "candidates": [_person(u) for u in people],
            "can_set": cu.can("protocol.lock") or cu.can("users.manage")}


@router.put("/{protocol_id}/approver")
def set_approver(protocol_id: int, body: ApproverRequest,
                 cu: CurrentUser = Depends(require("protocol.lock", "users.manage")),
                 s: Session = Depends(db.get_session)):
    """Name the one person who approves or rejects, or clear it. The change
    goes in the form history like any other."""
    scope.require_sponsor_side(cu)
    p = scope.protocol_or_404(s, cu, protocol_id)
    u = None
    if body.user_id is not None:
        u = s.get(User, body.user_id)
        if u is None or u.org_id != p.org_id or u.role not in APPROVER_ROLES or not u.is_active:
            raise HTTPException(422, "The approver must be an active form builder or data manager on the sponsor's team")
    old = s.get(User, p.form_approver_id) if p.form_approver_id else None
    if (old.id if old else None) != (u.id if u else None):
        v = db.latest_version(s, protocol_id)
        s.add(FormFieldHistory(protocol_id=p.id, version=v.version if v else 0, field_id=None, attribute="approver",
                               old_value=old.email if old else None, new_value=u.email if u else None,
                               by=cu.user.email))
        p.form_approver_id = u.id if u else None
        s.commit()
    return {"approver": _person(u)}


# ------------------------------------------------------- add by hand

class NewField(BaseModel):
    """A field the protocol reading missed. `visit` may name a visit that is
    not on the form yet, which adds that visit."""
    visit: str
    name: str
    type: FieldType
    reason: str
    unit: str | None = None
    min: float | None = None
    max: float | None = None
    choices: list[str] | None = None
    required: bool = True
    repeats: int = 1


@router.post("/{protocol_id}/fields")
def add_field(protocol_id: int, body: NewField, cu: CurrentUser = Depends(require("form.edit")),
              s: Session = Depends(db.get_session)):
    """Add a field, and its visit if new, as a NEW version. The field starts
    as a draft and needs a decision like any other. It quotes nothing, so it
    carries the reason given instead and is marked as added by hand."""
    p = scope.protocol_or_404(s, cu, protocol_id)
    v = db.latest_version(s, protocol_id)
    if not v:
        raise HTTPException(404, "Extract the form first")
    if v.state == "locked":
        raise HTTPException(409, LOCKED)
    visit, name, reason = body.visit.strip(), body.name.strip(), body.reason.strip()
    if not visit or not name:
        raise HTTPException(422, "A new field needs a visit and a name")
    if len(reason) < 5:
        raise HTTPException(422, "Say why the field is needed, so the decision can be explained later")
    if visit == foundation.VISIT:
        raise HTTPException(422, f"{foundation.VISIT} is fixed; add the field to a visit")
    choices = [c.strip() for c in (body.choices or []) if c.strip()] or None
    if body.type == "choice" and not choices:
        raise HTTPException(422, "A choice field needs at least one choice")
    if body.min is not None and body.max is not None and body.min > body.max:
        raise HTTPException(422, f"min {body.min} is above max {body.max}")
    if body.repeats < 1:
        raise HTTPException(422, "repeats must be at least 1")
    draft = DraftECRF.model_validate(v.content)
    form = next((f for f in draft.forms if f.visit == visit), None)
    new_visit = form is None
    if new_visit:
        template = next((f.form for f in draft.forms if f.visit != foundation.VISIT), "Assessments")
        form = VisitForm(visit=visit, form=template, fields=[foundation.visit_date()])
        draft.forms.append(form)
    if any(f.name.casefold() == name.casefold() for f in form.fields):
        raise HTTPException(422, f"{visit} already has a field called {name}")
    numeric = body.type in ("integer", "decimal")
    fld = FieldDef(name=name, type=body.type, required=body.required, repeats=body.repeats,
                   unit=(body.unit or "").strip() or None if numeric else None,
                   min=body.min if numeric else None, max=body.max if numeric else None,
                   choices=choices if body.type == "choice" else None,
                   source=Source(section="added by hand", quote=f"Added by hand: {reason}"[:2000]),
                   origin="manual", verdict="unchecked")
    form.fields.append(fld)
    draft = DraftECRF.model_validate(draft.model_dump())
    added = next(f for f in next(x for x in draft.forms if x.visit == visit).fields if f.name == name)
    draft.version = v.version + 1
    nv = db.save_version(s, p, draft.model_dump(), cu.user.email,
                         note=f"added {name} to {visit}" + (" (new visit)" if new_visit else "") + " by hand")
    s.add(FormFieldHistory(protocol_id=p.id, version=nv.version, field_id=added.field_id, attribute="added",
                           old_value=None, new_value=f"{visit}: {name}", by=cu.user.email, reason=reason))
    s.commit()
    return {"version": nv.version, "field_id": added.field_id, "new_visit": new_visit}


# ----------------------------------------------- comments and form history

class CommentCreate(BaseModel):
    field_id: str
    body: str


def _comment_row(c: FieldComment) -> dict:
    return {"id": c.id, "version": c.version, "field_id": c.field_id, "author": c.author, "body": c.body,
            "created_at": c.created_at.isoformat(),
            "resolved_at": c.resolved_at.isoformat() if c.resolved_at else None, "resolved_by": c.resolved_by}


def _field_ids(s: Session, protocol_id: int) -> set[str]:
    v = db.latest_version(s, protocol_id)
    if v is None:
        return set()
    return {f.field_id for form in DraftECRF.model_validate(v.content).forms for f in form.fields}


@router.get("/{protocol_id}/comments")
def list_comments(protocol_id: int, cu: CurrentUser = Depends(require("protocol.view")),
                  s: Session = Depends(db.get_session)):
    """The sponsor's working notes on the form. A site sees the locked form,
    not the conversation that produced it."""
    scope.require_sponsor_side(cu)
    scope.protocol_or_404(s, cu, protocol_id)
    rows = s.scalars(select(FieldComment).where(FieldComment.protocol_id == protocol_id)
                     .order_by(FieldComment.created_at, FieldComment.id))
    return [_comment_row(c) for c in rows]


@router.post("/{protocol_id}/comments")
def add_comment(protocol_id: int, body: CommentCreate,
                cu: CurrentUser = Depends(require("form.edit", "protocol.lock")),
                s: Session = Depends(db.get_session)):
    scope.protocol_or_404(s, cu, protocol_id)
    text = body.body.strip()
    if not text:
        raise HTTPException(422, "A comment needs some text")
    if body.field_id not in _field_ids(s, protocol_id):
        raise HTTPException(404, "field not found")
    c = FieldComment(protocol_id=protocol_id, version=db.latest_version(s, protocol_id).version,
                     field_id=body.field_id, author=cu.user.email, body=text[:2000])
    s.add(c)
    s.commit()
    return _comment_row(c)


@router.post("/{protocol_id}/comments/{comment_id}/resolve")
def resolve_comment(protocol_id: int, comment_id: int,
                    cu: CurrentUser = Depends(require("form.edit", "protocol.lock")),
                    s: Session = Depends(db.get_session)):
    scope.protocol_or_404(s, cu, protocol_id)
    c = s.get(FieldComment, comment_id)
    if c is None or c.protocol_id != protocol_id:
        raise HTTPException(404, "comment not found")
    if c.resolved_at is None:
        c.resolved_at, c.resolved_by = utcnow(), cu.user.email
        s.commit()
    return _comment_row(c)


@router.get("/{protocol_id}/form-history")
def form_history(protocol_id: int, field_id: str | None = None,
                 cu: CurrentUser = Depends(require("protocol.view")),
                 s: Session = Depends(db.get_session)):
    scope.require_sponsor_side(cu)
    scope.protocol_or_404(s, cu, protocol_id)
    q = select(FormFieldHistory).where(FormFieldHistory.protocol_id == protocol_id)
    if field_id:
        q = q.where(FormFieldHistory.field_id == field_id)
    rows = s.scalars(q.order_by(FormFieldHistory.at.desc(), FormFieldHistory.id.desc()))
    return [{"id": h.id, "version": h.version, "field_id": h.field_id, "attribute": h.attribute,
             "old_value": h.old_value, "new_value": h.new_value, "by": h.by, "at": h.at.isoformat(),
             "reason": h.reason} for h in rows]


# ---------------------------------------------------------------- lock

@router.post("/{protocol_id}/lock")
def lock(protocol_id: int, cu: CurrentUser = Depends(require("protocol.lock")),
         s: Session = Depends(db.get_session)):
    """Freeze the latest version. Allowed only once every field has been
    approved or rejected; sites only ever see a locked form. The built-in
    edit checks are generated here, from the form as it stands."""
    p = scope.protocol_or_404(s, cu, protocol_id)
    db.lock_protocol_row(s, protocol_id)
    v = db.latest_version(s, protocol_id)
    if not v:
        raise HTTPException(404, "no draft to lock")
    if v.state == "locked":
        return {"version": v.version, "state": "locked", "locked_by": v.locked_by,
                "locked_at": v.locked_at.isoformat() if v.locked_at else None}
    if jobs.active_job(s, protocol_id):
        raise HTTPException(409, "An extraction is queued or running for this protocol. Wait for "
                                 "it to finish and review its result before locking.")
    left = _lock_blockers(v.content)
    if left["draft"] or left["flagged"]:
        raise HTTPException(
            409, f"{left['draft']} draft and {left['flagged']} flagged field(s) still need a "
                 f"decision before the form can be locked")
    v.state, v.locked_by, v.locked_at = "locked", cu.user.email, utcnow()
    s.add(FormFieldHistory(protocol_id=protocol_id, version=v.version, field_id=None, attribute="state",
                           old_value="draft", new_value="locked", by=cu.user.email))
    checks.ensure(s, p, DraftECRF.model_validate(v.content), v.version)
    notify.form_locked(s, p)
    s.commit()
    return {"version": v.version, "state": "locked", "locked_by": v.locked_by,
            "locked_at": v.locked_at.isoformat()}
