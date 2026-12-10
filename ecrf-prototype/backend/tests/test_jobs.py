"""Background extraction jobs: queueing, running, failure, recovery."""

from dataclasses import replace
from datetime import timedelta

import pytest
from conftest import BUILDER, login
from fastapi.testclient import TestClient
from sqlalchemy import delete, select

from ecrf import extraction, jobs
from ecrf.api import protocols as protocols_api
from ecrf.api.app import app
from ecrf.config import config
from ecrf.storage import db
from ecrf.storage.models import ECRFVersion, ExtractionJob


@pytest.fixture
def client(demo_accounts):
    with TestClient(app) as c:
        login(c, BUILDER)  # loading and extracting a protocol is the builder's job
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

    monkeypatch.setattr(extraction, "compute_draft", boom)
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


# ---------------------------------------------------------- review fixes

def _old() -> "jobs.datetime":
    return jobs._now() - timedelta(minutes=config.job_stale_minutes + 1)


def test_long_job_with_recent_heartbeat_is_not_taken_over(sample_id):
    with db.session() as s:
        j = jobs.enqueue(s, sample_id, "test")
        j.status, j.attempts, j.worker_id = "running", 1, "w1"
        j.started_at = jobs._now() - timedelta(hours=2)   # long extraction...
        j.heartbeat_at = jobs._now()                       # ...but its worker is alive
        job_id = j.id
    with db.session() as s:
        assert jobs.requeue_stale(s) == 0
        assert s.get(ExtractionJob, job_id).status == "running"
    with db.session() as s:
        s.get(ExtractionJob, job_id).heartbeat_at = _old()  # worker went silent
    with db.session() as s:
        assert jobs.requeue_stale(s) == 1


def test_heartbeat_is_sent_while_extraction_runs(sample_id, monkeypatch):
    import time
    monkeypatch.setattr(jobs, "config", replace(config, job_heartbeat_seconds=0.05))
    real = extraction.compute_draft

    def slow(*a, **k):
        time.sleep(0.4)
        return real(*a, **k)
    monkeypatch.setattr(extraction, "compute_draft", slow)
    with db.session() as s:
        job_id = jobs.enqueue(s, sample_id, "test").id
    with db.session() as s:
        started = jobs.claim_next(s, "w1").started_at
    assert jobs.process(job_id, "w1", 1) == "done"
    with db.session() as s:
        assert s.get(ExtractionJob, job_id).heartbeat_at > started


def test_result_is_discarded_if_the_job_was_taken_over(sample_id, monkeypatch):
    real = extraction.compute_draft

    def taken_over_midway(*a, **k):
        with db.session() as other:  # stale requeue + another worker's claim
            j = other.get(ExtractionJob, job_id)
            j.worker_id, j.attempts = "w2", 2
        return real(*a, **k)
    monkeypatch.setattr(extraction, "compute_draft", taken_over_midway)
    with db.session() as s:
        job_id = jobs.enqueue(s, sample_id, "test").id
        before = len(s.scalars(select(ECRFVersion)
                               .where(ECRFVersion.protocol_id == sample_id)).all())
    with db.session() as s:
        jobs.claim_next(s, "w1")
    assert jobs.process(job_id, "w1", 1) == "superseded"
    with db.session() as s:
        j = s.get(ExtractionJob, job_id)
        assert (j.status, j.worker_id, j.result_version) == ("running", "w2", None)
        after = s.scalars(select(ECRFVersion).where(ECRFVersion.protocol_id == sample_id)).all()
        assert len(after) == before  # the old attempt saved nothing


@pytest.mark.skipif(db.IS_SQLITE, reason="row locking needs Postgres")
def test_two_extract_requests_at_once_create_one_job(sample_id):
    import threading
    s1 = db.SessionLocal()
    first = jobs.enqueue(s1, sample_id, "a")       # holds the protocol row lock
    out = {}

    def second():
        with db.session() as s2:
            out["id"] = jobs.enqueue(s2, sample_id, "b").id
    t = threading.Thread(target=second)
    t.start()
    t.join(timeout=1)
    assert t.is_alive()                            # waiting for the lock
    s1.commit()
    t.join(timeout=10)
    assert out["id"] == first.id                   # found the first job, made none
    s1.close()
    with db.session() as s:
        n = s.scalars(select(ExtractionJob).where(ExtractionJob.protocol_id == sample_id)).all()
        assert len(n) == 1


@pytest.mark.skipif(db.IS_SQLITE, reason="row locking needs Postgres")
def test_two_workers_never_requeue_the_same_stale_job(sample_id):
    with db.session() as s:
        j = jobs.enqueue(s, sample_id, "test")
        j.status, j.attempts, j.worker_id, j.started_at = "running", 1, "dead", _old()
    s1, s2 = db.SessionLocal(), db.SessionLocal()
    try:
        assert jobs.requeue_stale(s1) == 1   # s1 holds the row, not committed
        assert jobs.requeue_stale(s2) == 0   # s2 skips it instead of handling it too
    finally:
        s1.rollback(), s2.rollback()
        s1.close(), s2.close()


# ------------------------------------------- the Extract button's queue path

def _confirm_visits(client, pid):
    plan = client.post(f"/api/protocols/{pid}/extract/visits").json()
    return client.put(f"/api/protocols/{pid}/visits", json={"visits": plan["visits"]}).json()


def test_extract_fields_in_queue_mode_returns_a_job_and_worker_runs_it(client, sample_id, queue_mode):
    plan = _confirm_visits(client, sample_id)
    r = client.post(f"/api/protocols/{sample_id}/extract/fields")
    assert r.status_code == 202
    job = r.json()["job"]
    assert (job["status"], job["kind"]) == ("queued", "fields")
    with db.session() as s:
        before = len(s.scalars(select(ECRFVersion).where(ECRFVersion.protocol_id == sample_id)).all())

    assert jobs.run_once("test-worker") == job["id"]

    done = client.get(f"/api/jobs/{job['id']}").json()
    assert done["status"] == "done" and done["result_version"] == before + 1
    draft = client.get(f"/api/protocols/{sample_id}/draft").json()["draft"]
    # Pass two ran on the confirmed visit list.
    assert draft["summary"]["visits"] == len(plan["visits"])
    assert draft["forms"] and draft["summary"]["fields_kept"] > 0


def test_extract_fields_inline_still_answers_with_the_version(client, sample_id):
    _confirm_visits(client, sample_id)
    r = client.post(f"/api/protocols/{sample_id}/extract/fields")
    assert r.status_code == 200 and r.json()["version"] >= 1


def test_a_fields_job_without_a_confirmed_visit_list_fails_plainly(client, sample_id):
    with db.session() as s:
        job_id = jobs.enqueue(s, sample_id, "test", kind="fields").id
    jobs.run_once("test-worker")
    j = client.get(f"/api/jobs/{job_id}").json()
    assert j["status"] == "failed" and "visit list" in j["error"]


def test_the_worker_holds_no_database_connection_while_the_model_runs(sample_id, monkeypatch):
    # A real run is minutes of model calls. An open transaction across them
    # can be dropped by Postgres after the calls are paid for.
    monkeypatch.setattr(jobs, "config", replace(config, job_heartbeat_seconds=60))
    real, seen = extraction.compute_draft, []

    def watching(*a, **k):
        seen.append(db._engine.pool.checkedout())
        return real(*a, **k)
    monkeypatch.setattr(extraction, "compute_draft", watching)
    with db.session() as s:
        job_id = jobs.enqueue(s, sample_id, "test").id
    with db.session() as s:
        jobs.claim_next(s, "w1")
    assert jobs.process(job_id, "w1", 1) == "done"
    assert seen == [0]


def test_a_run_that_found_no_visits_is_not_cached(client, monkeypatch):
    # The Foundation form is always added, so "has forms" never meant "found
    # something"; the visit count does.
    from ecrf.storage.models import ExtractionCache

    pid = client.post("/api/protocols/sample").json()["id"]

    real = extraction.compute_draft

    def found_nothing(*a, **k):
        draft, note = real(*a, **k)
        draft.summary = {**draft.summary, "visits": 0}
        return draft, note
    monkeypatch.setattr(extraction, "compute_draft", found_nothing)
    with db.session() as s:
        s.execute(delete(ExtractionCache))
    r = client.post(f"/api/protocols/{pid}/extract?refresh=true")
    assert r.status_code == 200
    with db.session() as s:
        assert s.scalars(select(ExtractionCache)).first() is None
