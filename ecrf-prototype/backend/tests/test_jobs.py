"""Background extraction jobs: queueing, running, failure, recovery."""

from dataclasses import replace
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select

from ecrf import extraction, jobs
from ecrf.api import protocols as protocols_api
from ecrf.api.app import app
from ecrf.config import config
from ecrf.storage import db
from ecrf.storage.models import ECRFVersion, ExtractionJob


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture
def sample_id(client):
    pid = client.post("/api/protocols/sample").json()["id"]
    with db.session() as s:  # each test starts with an empty queue
        s.execute(delete(ExtractionJob))
    return pid


@pytest.fixture
def queue_mode(monkeypatch):
    monkeypatch.setattr(protocols_api, "config", replace(config, extract_mode="queue"))


def test_extract_in_queue_mode_returns_a_job_and_worker_runs_it(client, sample_id, queue_mode):
    r = client.post(f"/api/protocols/{sample_id}/extract")
    assert r.status_code == 202
    job = r.json()["job"]
    assert job["status"] == "queued"

    # Clicking Extract again while it is queued returns the same job.
    again = client.post(f"/api/protocols/{sample_id}/extract").json()["job"]
    assert again["id"] == job["id"]

    with db.session() as s:
        before = s.scalars(select(ECRFVersion).where(ECRFVersion.protocol_id == sample_id)).all()

    assert jobs.run_once("test-worker") == job["id"]

    done = client.get(f"/api/jobs/{job['id']}").json()
    assert done["status"] == "done" and done["attempts"] == 1
    assert done["result_version"] == len(before) + 1
    listed = next(p for p in client.get("/api/protocols").json() if p["id"] == sample_id)
    assert listed["job"]["status"] == "done"
    assert jobs.run_once("test-worker") is None  # queue now empty


def test_failed_job_records_the_error(client, sample_id, monkeypatch):
    def boom(*_a, **_k):
        raise RuntimeError("provider said no")

    monkeypatch.setattr(extraction, "run_extraction", boom)
    with db.session() as s:
        job_id = jobs.enqueue(s, sample_id, "test").id
    jobs.run_once("test-worker")
    j = client.get(f"/api/jobs/{job_id}").json()
    assert j["status"] == "failed" and "provider said no" in j["error"]


def test_job_left_running_by_a_dead_worker_is_requeued_then_given_up(sample_id):
    with db.session() as s:
        j = jobs.enqueue(s, sample_id, "test")
        j.status, j.attempts = "running", 1
        j.started_at = jobs._now() - timedelta(minutes=config.job_stale_minutes + 1)
        job_id = j.id
    with db.session() as s:
        assert jobs.requeue_stale(s) == 1
    with db.session() as s:
        j = s.get(ExtractionJob, job_id)
        assert j.status == "queued"
        j.status, j.attempts = "running", config.job_max_attempts
        j.started_at = jobs._now() - timedelta(minutes=config.job_stale_minutes + 1)
    with db.session() as s:
        jobs.requeue_stale(s)
    with db.session() as s:
        assert s.get(ExtractionJob, job_id).status == "failed"


@pytest.mark.skipif(db.IS_SQLITE, reason="row locking needs Postgres")
def test_two_workers_never_take_the_same_job(client):
    ids = [client.post("/api/protocols/sample").json()["id"]]
    with db.session() as s:
        s.execute(delete(ExtractionJob))
        a = jobs.enqueue(s, ids[0], "test")
        b = ExtractionJob(protocol_id=ids[0], status="queued", requested_by="test",
                          attempts=0, created_at=jobs._now())
        s.add(b)
    s1, s2 = db.SessionLocal(), db.SessionLocal()
    try:
        j1 = jobs.claim_next(s1, "w1")   # s1 holds its row lock, not committed
        j2 = jobs.claim_next(s2, "w2")   # must skip the locked row
        assert j1 and j2 and j1.id != j2.id
        assert {j1.id, j2.id} == {a.id, b.id}
    finally:
        s1.rollback(), s2.rollback()
        s1.close(), s2.close()
