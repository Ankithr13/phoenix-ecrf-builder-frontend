"""A small job queue for extraction runs, stored in the database.

Why a queue: extraction on a real protocol takes minutes (about ten for a
76 page protocol). Doing it inside a web request ties up a web worker and
hits proxy timeouts. Instead the API inserts a job row and returns at once,
and one or more worker processes (`python -m ecrf.worker`) do the work.

Why the database and not Redis: Postgres is already there, and
SELECT ... FOR UPDATE SKIP LOCKED gives safe hand-out to many workers with
no extra service to run or pay for. At this project's volume (a handful of
protocols a day) that is plenty.
"""

import logging
import threading
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from ecrf import extraction
from ecrf.config import config
from ecrf.storage import db
from ecrf.storage.models import ExtractionJob, Protocol

log = logging.getLogger("ecrf.jobs")

ACTIVE = ("queued", "running")


def _now() -> datetime:
    # Stored without timezone, like the other timestamps in this schema.
    return datetime.now(UTC).replace(tzinfo=None)


def to_dict(j: ExtractionJob) -> dict:
    return {
        "id": j.id, "protocol_id": j.protocol_id, "status": j.status,
        "attempts": j.attempts, "error": j.error, "result_version": j.result_version,
        "refresh": bool(j.refresh),
        "kind": j.kind or "full",
        "requested_by": j.requested_by,
        "created_at": j.created_at.isoformat() if j.created_at else None,
        "started_at": j.started_at.isoformat() if j.started_at else None,
        "finished_at": j.finished_at.isoformat() if j.finished_at else None,
        "heartbeat_at": j.heartbeat_at.isoformat() if j.heartbeat_at else None,
    }


def active_job(s: Session, protocol_id: int) -> ExtractionJob | None:
    return s.scalars(
        select(ExtractionJob)
        .where(ExtractionJob.protocol_id == protocol_id, ExtractionJob.status.in_(ACTIVE))
        .order_by(ExtractionJob.id.desc()).limit(1)
    ).first()


def enqueue(s: Session, protocol_id: int, user: str, backend: str | None = None,
            refresh: bool = False, kind: str = "full") -> ExtractionJob:
    """Add a job, or return the one already queued or running for this
    protocol. Clicking Extract twice must not pay for two runs.

    The protocol row is locked first, so two requests arriving together
    take turns: the second waits, then finds the first one's job. The lock
    is released when the caller commits. (SQLite has no row locks; it is
    only used for local development, one user at a time.)"""
    if not db.IS_SQLITE:
        s.execute(select(Protocol.id).where(Protocol.id == protocol_id).with_for_update())
    existing = active_job(s, protocol_id)
    if existing:
        return existing
    j = ExtractionJob(protocol_id=protocol_id, status="queued", backend=backend, kind=kind,
                      refresh=refresh, requested_by=user, attempts=0, created_at=_now())
    s.add(j)
    s.flush()
    return j


def requeue_stale(s: Session) -> int:
    """Jobs whose worker stopped sending heartbeats (it crashed or was
    redeployed) go back in the queue, up to JOB_MAX_ATTEMPTS; after that
    they are marked failed. A job is judged by its last heartbeat, not its
    start time, so a long extraction on a live worker is left alone.

    SKIP LOCKED: if two workers look at the same moment, each stale job is
    handled by only one of them."""
    cutoff = _now() - timedelta(minutes=config.job_stale_minutes)
    last_seen = func.coalesce(ExtractionJob.heartbeat_at, ExtractionJob.started_at)
    q = select(ExtractionJob).where(ExtractionJob.status == "running", last_seen < cutoff)
    if not db.IS_SQLITE:
        q = q.with_for_update(skip_locked=True)
    stale = s.scalars(q).all()
    for j in stale:
        if j.attempts >= config.job_max_attempts:
            j.status, j.finished_at = "failed", _now()
            j.error = f"worker stopped responding {j.attempts} times; giving up"
        else:
            j.status, j.worker_id, j.heartbeat_at = "queued", None, None
    return len(stale)


def claim_next(s: Session, worker_id: str) -> ExtractionJob | None:
    """Take the oldest queued job. SKIP LOCKED means two workers asking at the
    same moment get different jobs instead of waiting on each other."""
    q = (select(ExtractionJob).where(ExtractionJob.status == "queued")
         .order_by(ExtractionJob.id).limit(1))
    if not db.IS_SQLITE:
        q = q.with_for_update(skip_locked=True)
    j = s.scalars(q).first()
    if not j:
        return None
    if db.IS_SQLITE:
        # SQLite has no row locks; a conditional update does the same job.
        n = s.execute(update(ExtractionJob)
                      .where(ExtractionJob.id == j.id, ExtractionJob.status == "queued")
                      .values(status="running")).rowcount
        if n == 0:
            return None
    j.status, j.worker_id = "running", worker_id
    j.started_at = j.heartbeat_at = _now()
    j.attempts = (j.attempts or 0) + 1
    j.error = None
    return j


def _owner(job_id: int, worker_id: str, attempt: int):
    """WHERE clause matching the job only while this attempt still owns it.
    If the job was requeued and claimed again, attempts has moved on."""
    return (ExtractionJob.id == job_id, ExtractionJob.status == "running",
            ExtractionJob.worker_id == worker_id, ExtractionJob.attempts == attempt)


def heartbeat(job_id: int, worker_id: str, attempt: int) -> bool:
    """Record that this attempt is alive. False if it no longer owns the job."""
    with db.session() as s:
        n = s.execute(update(ExtractionJob).where(*_owner(job_id, worker_id, attempt))
                      .values(heartbeat_at=_now())).rowcount
    return n == 1


class _Heartbeat:
    """Calls heartbeat() every JOB_HEARTBEAT_SECONDS on a background thread
    while the extraction runs in the foreground."""

    def __init__(self, job_id: int, worker_id: str, attempt: int):
        self.args = (job_id, worker_id, attempt)
        self.stop = threading.Event()
        self.thread = threading.Thread(target=self._run, daemon=True)

    def _run(self) -> None:
        while not self.stop.wait(config.job_heartbeat_seconds):
            try:
                if not heartbeat(*self.args):
                    log.warning("job %s: no longer owned by this attempt", self.args[0])
                    return
            except Exception:  # a missed beat is retried on the next tick
                log.exception("job %s: heartbeat failed", self.args[0])

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *_exc):
        self.stop.set()
        self.thread.join(timeout=5)


def _still_owned(s: Session, job_id: int, worker_id: str, attempt: int) -> ExtractionJob | None:
    """Lock the job row and return it only if this attempt still owns it.
    Holding the lock until commit means a requeue cannot slip in between
    the check and saving the result."""
    q = select(ExtractionJob).where(*_owner(job_id, worker_id, attempt))
    if not db.IS_SQLITE:
        q = q.with_for_update()
    return s.scalars(q.execution_options(populate_existing=True)).first()


def process(job_id: int, worker_id: str | None = None, attempt: int | None = None) -> str:
    """Run one claimed job to completion. Returns the final status, or
    "superseded" if the job was taken over meanwhile, in which case nothing
    from this attempt is saved.

    Three steps, so that no database transaction stays open while the model
    runs (minutes on a real protocol; Postgres may drop an idle transaction
    or its connection in that time, after the calls have been paid for):
    read what the run needs, run it with no session, then save in one short
    transaction that first checks this attempt still owns the job."""
    with db.session() as s:
        j = s.get(ExtractionJob, job_id)
        p = s.get(Protocol, j.protocol_id) if j else None
        if not j or not p:
            if j:
                j.status, j.error, j.finished_at = "failed", "protocol not found", _now()
            return "failed"
        worker_id = worker_id or j.worker_id
        attempt = attempt if attempt is not None else j.attempts
        kind, backend, refresh, user = j.kind or "full", j.backend, bool(j.refresh), j.requested_by
        protocol_id = p.id
        doc = extraction.document_from_protocol(p)
        plan = dict(p.extraction_plan or {})
        hit = extraction.cached_result(s, p.text_hash, backend, refresh) if kind == "full" else None

    try:
        with _Heartbeat(job_id, worker_id, attempt):
            if kind == "fields":
                if not plan.get("visits"):
                    raise RuntimeError("no confirmed visit list to extract fields for")
                draft, note = extraction.compute_fields(doc, plan, protocol_id,
                                                        backend=backend, refresh=refresh)
            else:
                draft, note = extraction.compute_draft(
                    doc, protocol_id, backend=backend, refresh=refresh, hit=hit,
                    log=lambda msg: log.info("job %s: %s", job_id, msg))
        with db.session() as s:
            j = _still_owned(s, job_id, worker_id, attempt)
            if j is None:
                log.warning("job %s: taken over by another attempt; result discarded", job_id)
                return "superseded"
            v = extraction.save_result(s, s.get(Protocol, protocol_id), draft, note, user,
                                       backend=backend, cache_it=kind == "full" and hit is None)
            j.status, j.result_version, j.finished_at = "done", v.version, _now()
            log.info("job %s done: protocol %s -> v%s %s", job_id, protocol_id, v.version,
                     draft.summary.get("fields_kept"))
            return "done"
    except Exception as e:  # report the provider's error to the user plainly
        with db.session() as s:
            j = _still_owned(s, job_id, worker_id, attempt)
            if j is None:
                log.warning("job %s: failed after being taken over; ignoring", job_id)
                return "superseded"
            j.status, j.finished_at = "failed", _now()
            j.error = f"{type(e).__name__}: {e}"[:2000]
            log.exception("job %s failed", job_id)
            return "failed"


def run_once(worker_id: str) -> int | None:
    """Recover stale jobs, claim one, run it. Returns the job id, or None if
    the queue was empty."""
    with db.session() as s:
        requeue_stale(s)
        j = claim_next(s, worker_id)
        claimed = (j.id, j.attempts) if j else None
    if claimed is None:
        return None
    process(claimed[0], worker_id, claimed[1])
    return claimed[0]


def latest_for(s: Session, protocol_ids: list[int]) -> dict[int, ExtractionJob]:
    """Most recent job per protocol, for the protocol list."""
    if not protocol_ids:
        return {}
    rows = s.scalars(select(ExtractionJob)
                     .where(ExtractionJob.protocol_id.in_(protocol_ids))
                     .order_by(ExtractionJob.id)).all()
    out: dict[int, ExtractionJob] = {}
    for j in rows:
        out[j.protocol_id] = j
    return out
