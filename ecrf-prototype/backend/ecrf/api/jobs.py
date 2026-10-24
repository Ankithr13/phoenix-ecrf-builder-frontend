"""Extraction job status, polled by the frontend while a job runs."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ecrf import jobs
from ecrf.storage import db
from ecrf.storage.models import ExtractionJob

router = APIRouter(prefix="/api/jobs", tags=["jobs"])


@router.get("/{job_id}")
def get_job(job_id: int, s: Session = Depends(db.get_session)):
    j = s.get(ExtractionJob, job_id)
    if not j:
        raise HTTPException(404, "job not found")
    return jobs.to_dict(j)
