"""Protocol upload, extraction, draft review, approval.

Every route needs a signed-in user. What they may do comes from the one
permission table; what they may see comes from the scope helpers."""

import os
import shutil
import tempfile
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from ecrf import cdash, extraction, ingest, jobs
from ecrf.auth import scope
from ecrf.auth.permissions import CurrentUser, require
from ecrf.config import config
from ecrf.schema import DraftECRF, Status
from ecrf.storage import db
from ecrf.storage.models import ECRFVersion, ExtractionJob, Protocol, utcnow

router = APIRouter(prefix="/api/protocols", tags=["protocols"])

SAMPLE_PDF = config.data_dir / "sample" / "PHX-401-201_protocol.pdf"


def _doc_from_protocol(p: Protocol) -> ingest.Document:
    """Kept for callers that still import it; see extraction.py."""
    return extraction.document_from_protocol(p)


# ----------------------------------------------------------------- list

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
        })
    return out


# --------------------------------------------------------------- upload

@router.post("/upload")
async def upload(file: UploadFile = File(...),
                 cu: CurrentUser = Depends(require("protocol.upload")),
                 s: Session = Depends(db.get_session)):
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(400, "Only PDF protocols are supported in the prototype")
    # Everything the pipeline needs (text, sections, hash) is stored in the
    # database at upload, so the PDF itself is only needed for a moment. A
    # temp file keeps this working on hosts whose disk is wiped on redeploy,
    # and when several API instances run side by side.
    fd, tmp = tempfile.mkstemp(suffix=".pdf")
    try:
        with os.fdopen(fd, "wb") as f:
            shutil.copyfileobj(file.file, f)
        doc = ingest.load(tmp)
    except ingest.ScannedPDFError as e:
        raise HTTPException(422, str(e)) from e
    finally:
        Path(tmp).unlink(missing_ok=True)

    # The same document uploaded twice must not become two protocols that
    # drift apart under review. Match on the hash of the normalised text, so
    # a renamed file still counts as the same protocol.
    existing = s.scalars(select(Protocol).where(
        Protocol.text_hash == doc.hash, Protocol.org_id == cu.org.id)).first()
    if existing:
        return {"id": existing.id, "name": existing.name, "pages": existing.pages,
                "tokens_estimate": existing.tokens_estimate, "already_loaded": True}

    name = Path(file.filename).name.removesuffix(".pdf").removesuffix(".PDF").replace("_", " ")
    p = Protocol(
        name=name, filename=Path(file.filename).name, text_hash=doc.hash, normalised=doc.text,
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


def _reviewed(v: ECRFVersion) -> bool:
    """Has a human touched this version? A review always writes a version
    whose note is not the extraction note, and approval is only ever set by
    a person."""
    if not (v.note or "").startswith("initial extraction"):
        return True
    return any(f.get("status") == "approved"
               for form in v.content.get("forms", []) for f in form.get("fields", []))


@router.post("/{protocol_id}/extract")
def extract(protocol_id: int, backend: str | None = None, refresh: bool = False, force: bool = False,
            cu: CurrentUser = Depends(require("protocol.extract")),
            s: Session = Depends(db.get_session)):
    """Queue mode (production): store a job and return 202 at once; the
    worker runs it. Poll GET /api/jobs/{job_id}.
    Inline mode (local dev, tests): run now and return the result.
    A protocol already extracted with the same model and settings reuses
    that result for free; pass ?refresh=true to pay for a fresh run.
    Once a version has been reviewed, extracting again returns 409 unless
    ?force=true is passed."""
    p = scope.protocol_or_404(s, cu, protocol_id)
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
    if config.extract_mode == "queue":
        j = jobs.enqueue(s, p.id, cu.user.email, backend, refresh=refresh)
        s.commit()
        return JSONResponse(status_code=202, content={"job": jobs.to_dict(j)})
    try:
        v, draft = extraction.run_extraction(s, p, cu.user.email, backend=backend, refresh=refresh)
    except Exception as e:  # surface provider errors plainly
        raise HTTPException(502, f"extraction failed: {type(e).__name__}: {e}") from e
    s.commit()
    return {"version": v.version, "summary": draft.summary}


@router.get("/{protocol_id}/jobs")
def protocol_jobs(protocol_id: int, limit: int = 10,
                  cu: CurrentUser = Depends(require("protocol.view")),
                  s: Session = Depends(db.get_session)):
    scope.protocol_or_404(s, cu, protocol_id)
    rows = s.scalars(select(ExtractionJob).where(ExtractionJob.protocol_id == protocol_id)
                     .order_by(ExtractionJob.id.desc()).limit(min(limit, 50))).all()
    return [jobs.to_dict(j) for j in rows]


# --------------------------------------------------------------- draft

@router.get("/{protocol_id}/draft")
def get_draft(protocol_id: int,
              cu: CurrentUser = Depends(require("protocol.view", "study.view")),
              s: Session = Depends(db.get_session)):
    p = scope.protocol_or_404(s, cu, protocol_id)
    v = db.latest_version(s, protocol_id)
    if not v:
        return {"protocol": {"id": p.id, "name": p.name}, "version": None, "draft": None}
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
    }


@router.get("/{protocol_id}/versions")
def versions(protocol_id: int,
             cu: CurrentUser = Depends(require("protocol.view", "study.view")),
             s: Session = Depends(db.get_session)):
    scope.protocol_or_404(s, cu, protocol_id)
    rows = s.scalars(select(ECRFVersion).where(ECRFVersion.protocol_id == protocol_id)
                     .order_by(ECRFVersion.version)).all()
    return [{"version": r.version, "created_by": r.created_by,
             "created_at": r.created_at.isoformat(), "note": r.note,
             "summary": r.content.get("summary")} for r in rows]


@router.get("/{protocol_id}/section/{number}")
def section_text(protocol_id: int, number: str,
                 cu: CurrentUser = Depends(require("protocol.view", "study.view")),
                 s: Session = Depends(db.get_session)):
    """Lets the reviewer read the cited section without opening the PDF."""
    p = scope.protocol_or_404(s, cu, protocol_id)
    for sec in p.sections:
        if sec["number"] == number:
            return {"number": number, "title": sec["title"], "page": sec["page"],
                    "text": p.normalised[sec["start"]:sec["end"]]}
    raise HTTPException(404, "section not found")


# ------------------------------------------------------------- approve

class FieldChange(BaseModel):
    visit: str
    name: str
    status: Status | None = None
    min: float | None = None
    max: float | None = None
    required: bool | None = None
    repeats: int | None = None
    reviewer_note: str | None = None


class ReviewRequest(BaseModel):
    changes: list[FieldChange]
    note: str | None = None
    action: Literal["save", "approve_all_remaining"] = "save"


@router.post("/{protocol_id}/review")
def review(protocol_id: int, body: ReviewRequest,
           cu: CurrentUser = Depends(require("form.edit")),
           s: Session = Depends(db.get_session)):
    """Apply reviewer edits and write a NEW version. Never updates in place."""
    p = scope.protocol_or_404(s, cu, protocol_id)
    v = db.latest_version(s, protocol_id)
    if not v:
        raise HTTPException(404, "no draft to review")
    if v.state == "locked":
        raise HTTPException(409, LOCKED)
    draft = DraftECRF.model_validate(v.content)

    by_key = {(f.visit, fld.name): fld for f in draft.forms for fld in f.fields}
    applied = 0
    for ch in body.changes:
        fld = by_key.get((ch.visit, ch.name))
        if not fld:
            continue
        for attr in ("status", "min", "max", "required", "repeats"):
            val = getattr(ch, attr)
            if val is not None:
                setattr(fld, attr, val)
        if ch.status == "approved":
            fld.issue = "none"
        applied += 1

    if body.action == "approve_all_remaining":
        for fld in by_key.values():
            if fld.status == "draft":
                fld.status = "approved"

    draft.version = v.version + 1
    nv = db.save_version(s, p, draft.model_dump(), cu.user.email,
                         note=body.note or f"review: {applied} change(s)")
    s.commit()
    return {"version": nv.version, "applied": applied}


# ---------------------------------------------------------------- lock

@router.post("/{protocol_id}/lock")
def lock(protocol_id: int, cu: CurrentUser = Depends(require("form.lock")),
         s: Session = Depends(db.get_session)):
    """Freeze the latest version. Allowed only once every field has been
    approved or rejected; sites only ever see a locked form."""
    scope.protocol_or_404(s, cu, protocol_id)
    v = db.latest_version(s, protocol_id)
    if not v:
        raise HTTPException(404, "no draft to lock")
    if v.state == "locked":
        return {"version": v.version, "state": "locked", "locked_by": v.locked_by,
                "locked_at": v.locked_at.isoformat() if v.locked_at else None}
    left = _lock_blockers(v.content)
    if left["draft"] or left["flagged"]:
        raise HTTPException(
            409, f"{left['draft']} draft and {left['flagged']} flagged field(s) still need a "
                 f"decision before the form can be locked")
    v.state, v.locked_by, v.locked_at = "locked", cu.user.email, utcnow()
    s.commit()
    return {"version": v.version, "state": "locked", "locked_by": v.locked_by,
            "locked_at": v.locked_at.isoformat()}
