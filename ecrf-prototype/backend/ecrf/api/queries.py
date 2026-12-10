"""Queries run both ways and at four levels.

A sponsor questions what a site entered; a site asks the sponsor about a
value, a visit, a patient or the study as a whole. The other side
answers (only a site may attach a corrected value, because data entry is
the site's job) and the sponsor closes it, whichever side raised it. A status
is open, answered, closed or cancelled.

Every query belongs to one protocol and, so that a site only ever sees
its own traffic, to one site: the site that raised it, the site of the
patient it is about, or the site a sponsor chose to ask. A value keeps its
status while a query is on it; it cannot be approved until the query is
closed. An approved value can change only while the sponsor has one open, so
a site asking about it leaves the approval alone. Edit checks raise queries
here too, with raised_by "system"."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ecrf import notify
from ecrf.api.data import (
    EntryRequest,
    Reading,
    _locked_fields,
    open_query_counts,
    save_readings,
    shown,
)
from ecrf.auth import scope
from ecrf.auth.permissions import CurrentUser, require
from ecrf.storage import db
from ecrf.storage.models import (
    LIVE_QUERY,
    Observation,
    ObservationHistory,
    Organisation,
    Protocol,
    ProtocolSite,
    Query,
    QueryAnswer,
    Subject,
    utcnow,
)

router = APIRouter(tags=["queries"])

# The request limits are the column sizes, so an overlong question or answer
# is a 422 with a message, not a database error (PostgreSQL refuses what
# SQLite would quietly store). The frontend sets the same maxLength.
TEXT_MAX = Query.__table__.c.text.type.length                 # 1000, as answer_text and query_answer.text
VALUE_MAX = QueryAnswer.__table__.c.new_value.type.length     # 500
VISIT_MAX = Query.__table__.c.visit.type.length               # 200
QueryText = Annotated[str, Field(max_length=TEXT_MAX)]


class RaiseRequest(BaseModel):
    text: QueryText


class NewQueryRequest(BaseModel):
    """What the query is about, from the widest to the narrowest. Only
    `protocol_id` and `text` are required; a sponsor asking without a
    patient must name the site."""
    protocol_id: int
    text: QueryText
    site_org_id: int | None = None
    subject_code: str | None = None
    visit: Annotated[str, Field(max_length=VISIT_MAX)] | None = None
    observation_id: int | None = None


class AnswerRequest(BaseModel):
    text: QueryText
    new_value: Annotated[str, Field(max_length=VALUE_MAX)] | float | int | bool | None = None


# ------------------------------------------------------------- helpers

def _about(q: Query) -> str:
    if q.observation_id:
        return "value"
    if q.visit and q.subject_ref:
        return "visit"
    if q.subject_ref:
        return "patient"
    return "study"


def _may_answer(cu: CurrentUser, q: Query) -> bool:
    """The side that did not raise it. On the site side that is query.answer.
    The matrix gives the sponsor side no query.answer, but a site's question
    still needs a reply, so whoever may close one may reply to it in words."""
    if cu.org.type == q.raised_by_org:
        return False
    return cu.can("query.answer") if cu.org.type == "site" else cu.can("query.close")


def _value_unchanged(s: Session, q: Query) -> bool:
    """True for a query about one value when that value has not changed since."""
    if not q.observation_id:
        return False
    return s.scalars(select(ObservationHistory.id).where(
        ObservationHistory.observation_id == q.observation_id,
        ObservationHistory.changed_at >= q.raised_at)).first() is None


def _for_me(cu: CurrentUser | None, q: Query) -> bool:
    """Whether it is the caller's turn: to answer an open query, or to close
    one that has been answered. The nav badge counts these."""
    live = q.status in LIVE_QUERY
    can_answer = cu is not None and live and _may_answer(cu, q)
    can_close = cu is not None and live and cu.can("query.close")
    return (can_answer and q.status == "open") or (can_close and q.status == "answered")


def _rows(s: Session, queries: list[Query], cu: CurrentUser | None = None) -> list[dict]:
    """The rows for a list of queries. What each row names (protocol, value,
    patient, site, answers) is loaded for the whole list at once, one
    statement per kind, so a long list costs no more statements than a short one."""
    if not queries:
        return []
    qids = [q.id for q in queries]

    def by_id(model, ids):
        ids = sorted({i for i in ids if i})
        return {x.id: x for x in s.scalars(select(model).where(model.id.in_(ids)))} if ids else {}

    protocols = by_id(Protocol, (q.protocol_id for q in queries))
    observations = by_id(Observation, (q.observation_id for q in queries))
    subjects = by_id(Subject, (q.subject_ref for q in queries))
    sites = by_id(Organisation, (q.site_org_id for q in queries))
    counts = open_query_counts(s, list(observations)) if observations else {}
    answers: dict[int, list[QueryAnswer]] = {}
    for a in s.scalars(select(QueryAnswer).where(QueryAnswer.query_id.in_(qids)).order_by(QueryAnswer.id)):
        answers.setdefault(a.query_id, []).append(a)
    # The same test as _value_unchanged, for every query at once: a history
    # row on the query's value written at or after the query was raised.
    changed = set(s.scalars(select(Query.id).join(
        ObservationHistory, ObservationHistory.observation_id == Query.observation_id).where(
        Query.id.in_(qids), ObservationHistory.changed_at >= Query.raised_at).distinct()))

    out = []
    for q in queries:
        p = protocols.get(q.protocol_id)
        o = observations.get(q.observation_id) if q.observation_id else None
        subj = subjects.get(q.subject_ref) if q.subject_ref else None
        site = sites.get(q.site_org_id) if q.site_org_id else None
        live = q.status in LIVE_QUERY
        can_answer = cu is not None and live and _may_answer(cu, q)
        can_close = cu is not None and live and cu.can("query.close")
        out.append({
            "id": q.id, "protocol_id": q.protocol_id, "protocol_name": p.name if p else None,
            "about": _about(q),
            "site": site.code if site else None, "site_name": site.name if site else None,
            "subject": subj.code if subj else (o.subject_id if o else None),
            "visit": q.visit or (o.visit if o else None),
            "observation_id": o.id if o else None,
            "field": o.field_name if o else None, "repeat": o.repeat_num if o else None,
            "value": shown(o) if o else None, "observation_status": o.status if o else None,
            "open_query_count": counts.get(o.id, 0) if o else 0,
            "check_code": q.check_code,
            "status": q.status, "text": q.text,
            "raised_by": q.raised_by, "raised_by_org": q.raised_by_org, "raised_at": q.raised_at.isoformat(),
            "answer_text": q.answer_text, "answered_by": q.answered_by,
            "answered_at": q.answered_at.isoformat() if q.answered_at else None,
            # Every answer, oldest first. The three fields above are the latest.
            "answers": [{"text": a.text, "new_value": a.new_value, "answered_by": a.answered_by,
                         "answered_at": a.answered_at.isoformat()}
                        for a in answers.get(q.id, [])],
            "closed_by": q.closed_by, "closed_at": q.closed_at.isoformat() if q.closed_at else None,
            "close_reason": q.close_reason, "raised_by_role": q.raised_by_role,
            "cancelled_at": q.cancelled_at.isoformat() if q.cancelled_at else None, "cancel_reason": q.cancel_reason,
            "can_cancel": cu is not None and live and cu.org.type == "sponsor" and q.raised_by == cu.user.email,
            "needs_close_reason": live and bool(q.observation_id) and q.id not in changed,
            # For the caller: whether it is their turn to answer, or theirs to close.
            "can_answer": can_answer, "can_close": can_close,
            "for_me": _for_me(cu, q),
        })
    return out


def _row(s: Session, q: Query, cu: CurrentUser | None = None) -> dict:
    return _rows(s, [q], cu)[0]


_REASON_MAX = ObservationHistory.__table__.c.reason.type.length


def _history_reason(q: Query) -> str:
    """The reason written on a corrected value's history row. It names the
    query, and copies as much of its text as the column holds; the full
    text stays on the query."""
    head = f"query {q.id}: "
    room = _REASON_MAX - len(head)
    text = q.text if len(q.text) <= room else q.text[:room - 1] + "…"
    return head + text


def _visible_queries(s: Session, cu: CurrentUser, protocol_id: int):
    q = select(Query).where(Query.protocol_id == protocol_id)
    if cu.site_ids is not None:
        q = q.where(Query.site_org_id.in_(cu.site_ids))
    return q


def _visible_query(s: Session, cu: CurrentUser, query_id: int) -> Query:
    q = s.get(Query, query_id)
    if q is None:
        raise HTTPException(404, "query not found")
    if s.scalars(scope.visible_protocols(cu).where(Protocol.id == q.protocol_id)).first() is None:
        raise HTTPException(404, "query not found")
    if cu.site_ids is not None and q.site_org_id not in cu.site_ids:
        raise HTTPException(404, "query not found")
    return q


def _create(s: Session, cu: CurrentUser, body: NewQueryRequest) -> Query:
    p = scope.protocol_or_404(s, cu, body.protocol_id)
    scope.check_study_open(p)
    if not body.text.strip():
        raise HTTPException(422, "say what the question is")

    o = subj = None
    if body.observation_id is not None:
        o = s.scalars(scope.visible_observations(cu, p.id).where(Observation.id == body.observation_id)).first()
        if o is None:
            raise HTTPException(404, "observation not found")
        subj = s.get(Subject, o.subject_ref) if o.subject_ref else None
        live = s.scalars(select(Query).where(Query.observation_id == o.id, Query.status.in_(LIVE_QUERY))).first()
        if live:
            raise HTTPException(409, f"query {live.id} is already {live.status} on this value")
    elif body.subject_code:
        subj = s.scalars(scope.visible_subjects(cu, p.id).where(Subject.code == body.subject_code.strip().upper())).first()
        if subj is None:
            raise HTTPException(404, "patient not found")

    visit = (body.visit or "").strip() or (o.visit if o else None)
    if visit and not o:
        visits = {f["visit"] for v in [db.locked_version(s, p.id)] if v for f in v.content.get("forms", [])}
        if visits and visit not in visits:
            raise HTTPException(422, f"{visit} is not a visit on this form")

    # Which site this query belongs to.
    if cu.org.type == "site":
        site_id = cu.org.id
    elif subj is not None:
        site_id = subj.site_org_id
    elif body.site_org_id is not None:
        if cu.site_ids is not None and body.site_org_id not in cu.site_ids:
            raise HTTPException(404, "site not found")
        assigned = s.scalars(select(ProtocolSite).where(ProtocolSite.protocol_id == p.id,
                                                        ProtocolSite.site_org_id == body.site_org_id)).first()
        if assigned is None:
            raise HTTPException(422, "that site is not assigned to this study")
        site_id = body.site_org_id
    else:
        raise HTTPException(422, "say which site the question is for, or pick a patient")

    q = Query(protocol_id=p.id, site_org_id=site_id, subject_ref=subj.id if subj else None,
              visit=visit if (visit and not o) else None, observation_id=o.id if o else None,
              raised_by=cu.user.email, raised_by_org=cu.org.type, raised_by_role=cu.role,
              text=body.text.strip(), status="open")
    s.add(q)
    try:
        s.flush()
        notify.query_raised(s, p, q, subj.code if subj else None)
        s.commit()
    except IntegrityError:
        # Another request opened one on this value since the check above.
        s.rollback()
        raise HTTPException(409, "a query is already open on this value") from None
    return q


# -------------------------------------------------------------- routes

@router.post("/api/queries")
def new_query(body: NewQueryRequest, cu: CurrentUser = Depends(require("query.raise")),
              s: Session = Depends(db.get_session)):
    """Either side, at any level: study, patient, visit, or one value."""
    q = _create(s, cu, body)
    return _row(s, q, cu)


@router.post("/api/data/{observation_id}/queries")
def raise_query(observation_id: int, body: RaiseRequest,
                cu: CurrentUser = Depends(require("query.raise")),
                s: Session = Depends(db.get_session)):
    """Shortcut from a value on screen."""
    o = s.get(Observation, observation_id)
    if o is None:
        raise HTTPException(404, "observation not found")
    q = _create(s, cu, NewQueryRequest(protocol_id=o.protocol_id, observation_id=o.id, text=body.text))
    return _row(s, q, cu)


@router.post("/api/queries/{query_id}/answer")
def answer_query(query_id: int, body: AnswerRequest,
                 cu: CurrentUser = Depends(require("query.answer", "query.close")),
                 s: Session = Depends(db.get_session)):
    """The side that did not raise it answers. Out of scope is a 404. A
    corrected value may only come from a site, only when the query is
    about one value, and goes through the same validation as data entry;
    the history row carries the query text as the reason."""
    q = _visible_query(s, cu, query_id)
    scope.check_study_open(s.get(Protocol, q.protocol_id))
    if q.status not in LIVE_QUERY:
        raise HTTPException(409, f"this query is {q.status}")
    if not _may_answer(cu, q):
        raise HTTPException(403, "your side raised this query; the other side answers it")
    has_value = body.new_value is not None and body.new_value != ""
    if has_value and not cu.can("data.enter"):
        raise HTTPException(403, "only site staff who enter data may change a value; answer in words")
    if has_value and not q.observation_id:
        raise HTTPException(422, "this query is not about one value, so there is nothing to correct")
    if has_value:
        o = s.get(Observation, q.observation_id)
        req = EntryRequest(protocol_id=o.protocol_id, subject_id=o.subject_id, visit=o.visit, readings=[])
        p, v, subj, fields = _locked_fields(s, cu, req)
        if fields.get(o.field_name) is None:
            raise HTTPException(404, "field is no longer on the locked form")
        save_readings(s, cu, p, v, subj, o.visit, fields,
                      [Reading(field_name=o.field_name, repeat_num=o.repeat_num, value=body.new_value)],
                      reason=_history_reason(q))
    now = utcnow()
    # A conditional write, not read-then-write: if the query was closed after
    # it was read above, this matches no row and the whole answer, including
    # any corrected value, is rolled back instead of reopening a closed query.
    done = s.execute(update(Query).where(Query.id == q.id, Query.status.in_(LIVE_QUERY)).values(
        status="answered", answer_text=body.text.strip(), answered_by=cu.user.email, answered_at=now))
    if done.rowcount != 1:
        s.rollback()
        raise HTTPException(409, "this query was closed or cancelled while you were answering")
    s.add(QueryAnswer(query_id=q.id, text=body.text.strip(), answered_by=cu.user.email, answered_at=now,
                      new_value=str(body.new_value) if has_value else None))
    subj = s.get(Subject, q.subject_ref) if q.subject_ref else None
    notify.query_answered(s, s.get(Protocol, q.protocol_id), q, subj.code if subj else None)
    s.commit()
    s.refresh(q)
    return _row(s, q, cu)


REASON_MAX = Query.__table__.c.close_reason.type.length      # 500, as cancel_reason


class CloseRequest(BaseModel):
    reason: Annotated[str, Field(max_length=REASON_MAX)] | None = None


@router.post("/api/queries/{query_id}/close")
def close_query(query_id: int, body: CloseRequest | None = None,
                cu: CurrentUser = Depends(require("query.close")),
                s: Session = Depends(db.get_session)):
    """Only the sponsor closes, whichever side raised it. The permission is
    the rule: a site has no route to end a question about its own data. Closing
    a query about a value that did not change says why."""
    q = _visible_query(s, cu, query_id)
    scope.check_study_open(s.get(Protocol, q.protocol_id))
    if q.status == "closed":
        return _row(s, q, cu)
    if q.status not in LIVE_QUERY:
        raise HTTPException(409, f"this query is {q.status}")
    reason = ((body.reason if body else None) or "").strip()
    if _value_unchanged(s, q) and not reason:
        raise HTTPException(422, "The value has not changed, so closing this query needs a reason")
    q.status, q.closed_by, q.closed_at, q.close_reason = "closed", cu.user.email, utcnow(), reason or None
    s.commit()
    return _row(s, q, cu)


class CancelRequest(BaseModel):
    reason: Annotated[str, Field(max_length=REASON_MAX)]


@router.post("/api/queries/{query_id}/cancel")
def cancel_query(query_id: int, body: CancelRequest, cu: CurrentUser = Depends(require("query.raise")),
                 s: Session = Depends(db.get_session)):
    """A sponsor role can withdraw a query they raised themselves, with a reason."""
    q = _visible_query(s, cu, query_id)
    scope.check_study_open(s.get(Protocol, q.protocol_id))
    if cu.org.type != "sponsor" or q.raised_by != cu.user.email:
        raise HTTPException(403, "Only the person on the sponsor side who raised a query can cancel it")
    if q.status not in LIVE_QUERY:
        raise HTTPException(409, f"this query is {q.status}")
    if not body.reason.strip():
        raise HTTPException(422, "Cancelling a query needs a reason")
    q.status, q.cancelled_at, q.cancel_reason = "cancelled", utcnow(), body.reason.strip()
    s.commit()
    return _row(s, q, cu)


def _listed(s: Session, cu: CurrentUser, status: str | None = None) -> list[Query]:
    """Every query the caller may see, newest first within each protocol.
    The list and the badge count both read this, so they cannot disagree."""
    out = []
    for p in s.scalars(scope.visible_protocols(cu)).all():
        q = _visible_queries(s, cu, p.id)
        if status:
            q = q.where(Query.status == status)
        out.extend(s.scalars(q.order_by(Query.raised_at.desc())).all())
    return out


@router.get("/api/queries")
def list_queries(status: str | None = None,
                 cu: CurrentUser = Depends(require("query.raise", "query.answer", "query.close")),
                 s: Session = Depends(db.get_session)):
    """Scoped as everything else: sponsors see queries on their protocols,
    sites and monitors see queries that belong to their sites."""
    return _rows(s, _listed(s, cu, status), cu)


@router.get("/api/queries/pending-count")
def pending_count(cu: CurrentUser = Depends(require("query.raise", "query.answer", "query.close")),
                  s: Session = Depends(db.get_session)):
    """For the nav badge: how many of the queries in the list above have
    for_me set, without building every row. Same permission, same scope."""
    return {"for_me": sum(1 for q in _listed(s, cu) if _for_me(cu, q))}
