"""Extraction job status, polled by the frontend while a job runs."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ecrf import jobs
from ecrf.auth import scope
from ecrf.auth.permissions import CurrentUser, require
from ecrf.storage import db
from ecrf.storage.models import ExtractionJob

router = APIRouter(prefix="/api/jobs", tags=["jobs"])


@router.get("/{job_id}")
def get_job(job_id: int, cu: CurrentUser = Depends(require("protocol.view")),
            s: Session = Depends(db.get_session)):
    j = s.get(ExtractionJob, job_id)
    if not j:
        raise HTTPException(404, "job not found")
    # A job on a protocol this user cannot see is a 404 too, like the protocol.
    scope.protocol_or_404(s, cu, j.protocol_id)
    return jobs.to_dict(j)
