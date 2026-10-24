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
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update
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
        "requested_by": j.requested_by,
        "created_at": j.created_at.isoformat() if j.created_at else None,
        "started_at": j.started_at.isoformat() if j.started_at else None,
        "finished_at": j.finished_at.isoformat() if j.finished_at else None,
    }


def active_job(s: Session, protocol_id: int) -> ExtractionJob | None:
    return s.scalars(
        select(ExtractionJob)
        .where(ExtractionJob.protocol_id == protocol_id, ExtractionJob.status.in_(ACTIVE))
        .order_by(ExtractionJob.id.desc()).limit(1)
    ).first()


def enqueue(s: Session, protocol_id: int, user: str, backend: str | None = None,
            refresh: bool = False) -> ExtractionJob:
    """Add a job, or return the one already queued or running for this
    protocol. Clicking Extract twice must not pay for two runs."""
    existing = active_job(s, protocol_id)
    if existing:
        return existing
    j = ExtractionJob(protocol_id=protocol_id, status="queued", backend=backend,
                      refresh=refresh, requested_by=user, attempts=0, created_at=_now())
    s.add(j)
    s.flush()
    return j


def requeue_stale(s: Session) -> int:
    """Jobs left 'running' by a worker that crashed or was redeployed go back
    in the queue, up to JOB_MAX_ATTEMPTS; after that they are marked failed."""
    cutoff = _now() - timedelta(minutes=config.job_stale_minutes)
    stale = s.scalars(select(ExtractionJob).where(
        ExtractionJob.status == "running", ExtractionJob.started_at < cutoff)).all()
    for j in stale:
        if j.attempts >= config.job_max_attempts:
            j.status, j.finished_at = "failed", _now()
            j.error = f"worker stopped responding {j.attempts} times; giving up"
        else:
            j.status, j.worker_id = "queued", None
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
    j.status, j.worker_id, j.started_at = "running", worker_id, _now()
    j.attempts = (j.attempts or 0) + 1
    j.error = None
    return j


def process(job_id: int) -> str:
    """Run one claimed job to completion. Returns the final status."""
    with db.session() as s:
        j = s.get(ExtractionJob, job_id)
        p = s.get(Protocol, j.protocol_id) if j else None
        if not j or not p:
            if j:
                j.status, j.error, j.finished_at = "failed", "protocol not found", _now()
            return "failed"
        try:
            v, draft = extraction.run_extraction(
                s, p, j.requested_by, backend=j.backend, refresh=bool(j.refresh),
                log=lambda msg: log.info("job %s: %s", job_id, msg))
            j.status, j.result_version, j.finished_at = "done", v.version, _now()
            log.info("job %s done: protocol %s -> v%s %s", job_id, p.id, v.version,
                     draft.summary.get("fields_kept"))
        except Exception as e:  # report the provider's error to the user plainly
            s.rollback()
            j = s.get(ExtractionJob, job_id)
            j.status, j.finished_at = "failed", _now()
            j.error = f"{type(e).__name__}: {e}"[:2000]
            log.exception("job %s failed", job_id)
        return j.status


def run_once(worker_id: str) -> int | None:
    """Recover stale jobs, claim one, run it. Returns the job id, or None if
    the queue was empty."""
    with db.session() as s:
        requeue_stale(s)
        j = claim_next(s, worker_id)
        job_id = j.id if j else None
    if job_id is not None:
        process(job_id)
    return job_id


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
