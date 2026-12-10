"""Fixes from the review of part 1 on dev: visit renames in per_form, the
per-call cache after a refresh, stale approvals, % in a database password,
locking while an extraction is queued, and partly approved visits."""

import os
from dataclasses import replace

import pytest
import sqlalchemy as sa
from conftest import APPROVER, BGH, BUILDER, login
from test_lock_sites_data import SBP, lock_and_assign, site_client, sponsor_draft, submit

import ecrf.api.protocols as protocols_mod
from ecrf import jobs, pipeline
from ecrf.config import config
from ecrf.extract import cache, get_extractor
from ecrf.ingest import load
from ecrf.schema import ExtractionPlan
from ecrf.storage import db, migrate
from ecrf.storage.models import Protocol

SAMPLE = os.path.join(os.path.dirname(__file__), "..", "data", "sample", "PHX-401-201_protocol.pdf")
DBP = "Diastolic Blood Pressure"


@pytest.fixture
def per_form(monkeypatch):
    cfg = replace(config, extract_strategy="per_form")
    monkeypatch.setattr(pipeline, "config", cfg)
    monkeypatch.setattr(protocols_mod, "config", cfg)


# ------------------------------------------------------- visits, per_form

def test_renamed_visit_keeps_its_forms(client, demo_accounts, per_form):
    login(client, BUILDER)
    pid = client.post("/api/protocols/sample").json()["id"]
    plan = client.post(f"/api/protocols/{pid}/extract/visits").json()
    before = sorted(f["name"] for f in plan["forms"] if "Week 4" in f["visits"])
    assert before

    visits = ["Week 4 (Day 28)" if v == "Week 4" else v for v in plan["visits"]]
    r = client.put(f"/api/protocols/{pid}/visits",
                   json={"visits": visits, "renamed": {"Week 4": "Week 4 (Day 28)"}})
    assert r.status_code == 200
    after = sorted(f["name"] for f in r.json()["forms"] if "Week 4 (Day 28)" in f["visits"])
    assert after == before
    assert r.json()["estimated_calls"] == len(r.json()["forms"])

    assert client.post(f"/api/protocols/{pid}/extract/fields").status_code == 200
    draft = client.get(f"/api/protocols/{pid}/draft").json()["draft"]
    week4 = next(f for f in draft["forms"] if f["visit"] == "Week 4 (Day 28)")
    assert week4["fields"], "the renamed visit is not empty"


def test_added_visit_gets_its_own_call_in_per_form(client, demo_accounts, per_form, monkeypatch):
    login(client, BUILDER)
    pid = client.post("/api/protocols/sample").json()["id"]
    plan = client.post(f"/api/protocols/{pid}/extract/visits").json()
    r = client.put(f"/api/protocols/{pid}/visits", json={"visits": [*plan["visits"], "Unscheduled"]})
    assert r.json()["estimated_calls"] == len(r.json()["forms"]) + 1

    doc = load(SAMPLE)
    ex = get_extractor("mock")
    asked = []
    real = ex.fields_for_visit
    monkeypatch.setattr(ex, "fields_for_visit", lambda ctx, v, vs: asked.append(v) or real(ctx, v, vs))
    p = ExtractionPlan(visits=r.json()["visits"], forms=r.json()["forms"])
    draft = pipeline.run_fields(doc, p, ex, pid)
    assert asked == ["Unscheduled"]
    assert [f.visit for f in draft.forms if f.visit in r.json()["visits"]] == r.json()["visits"]


# ---------------------------------------------------------------- cache

def test_forced_refresh_replaces_the_cached_answer(client):
    cache.put("k1", "m", [{"role": "user", "content": "x"}], "old", {"prompt_tokens": 1})
    cache.put("k1", "m", [{"role": "user", "content": "x"}], "new", {"prompt_tokens": 2})
    text, usage = cache.get("k1")
    assert text == "new" and usage == {"prompt_tokens": 2}


def test_a_concurrent_insert_of_the_same_key_keeps_the_stored_answer(client, monkeypatch):
    """Two runs that both missed insert the same key; the second must not
    fail the run, and the row already stored stays."""
    cache.put("race", "m", [{"role": "user", "content": "x"}], "first", {"prompt_tokens": 1})
    # The second run's read happened before the first run's insert committed,
    # so it finds no row and inserts.
    monkeypatch.setattr(cache, "select", lambda *a: sa.select(*a).where(sa.false()))
    cache.put("race", "m", [{"role": "user", "content": "x"}], "second", {"prompt_tokens": 2})
    monkeypatch.undo()
    assert cache.get("race") == ("first", {"prompt_tokens": 1})


def test_prompt_version_covers_every_model_facing_schema(monkeypatch):
    """The per-form strategy's schemas are part of the cache key too."""
    import importlib

    from ecrf import schema
    from ecrf.extract import prompts
    before = prompts.PROMPT_VERSION
    for name in ("model_plan_schema", "model_form_schema", "model_field_schema", "model_visits_schema"):
        real = getattr(schema, name)
        monkeypatch.setattr(schema, name, lambda real=real: {**real(), "x-changed": True})
        assert importlib.reload(prompts).PROMPT_VERSION != before, name
        monkeypatch.undo()
    assert importlib.reload(prompts).PROMPT_VERSION == before


# ------------------------------------------------------------ approvals

WHY = "corrected after checking the source"


def _entry(pid, subject, readings, visit="Week 4", reason=WHY):
    """Changing a submitted value needs a reason; a first entry ignores it."""
    return {"protocol_id": pid, "subject_id": subject, "visit": visit, "reason": reason,
            "readings": [{"field_name": f, "value": v} for f, v in readings]}


def test_approval_is_refused_when_the_value_changed_after_loading(client, demo_accounts):
    pid = sponsor_draft()
    approver = lock_and_assign(pid, "BGH")
    bgh = site_client(BGH)
    bgh.post(f"/api/studies/{pid}/subjects")
    bgh.post("/api/data/enter", json=_entry(pid, "BGH-001", [(SBP, 130)]))
    submit(bgh, pid, "BGH-001")

    row = approver.get(f"/api/protocols/{pid}/data").json()[0]
    bgh.post("/api/data/enter", json=_entry(pid, "BGH-001", [(SBP, 150)]))
    r = approver.post(f"/api/protocols/{pid}/data/approve",
                      json={"observation_ids": [row["id"]], "seen": {str(row["id"]): row["updated_at"]}})
    assert r.status_code == 409 and r.json()["detail"]["changed"] == [row["id"]]
    assert approver.get(f"/api/protocols/{pid}/data").json()[0]["status"] == "submitted"

    row = approver.get(f"/api/protocols/{pid}/data").json()[0]
    r = approver.post(f"/api/protocols/{pid}/data/approve",
                      json={"observation_ids": [row["id"]], "seen": {str(row["id"]): row["updated_at"]}})
    assert r.json() == {"approved": 1}
    row = approver.get(f"/api/protocols/{pid}/data").json()[0]
    assert row["value"] == "150" and row["approved_by"] == APPROVER


def test_approval_with_a_malformed_seen_time_is_refused_not_crashed(client, demo_accounts):
    pid = sponsor_draft()
    approver = lock_and_assign(pid, "BGH")
    bgh = site_client(BGH)
    bgh.post(f"/api/studies/{pid}/subjects")
    bgh.post("/api/data/enter", json=_entry(pid, "BGH-001", [(SBP, 130)]))
    submit(bgh, pid, "BGH-001")
    row = approver.get(f"/api/protocols/{pid}/data").json()[0]
    r = approver.post(f"/api/protocols/{pid}/data/approve",
                      json={"observation_ids": [row["id"]], "seen": {str(row["id"]): "yesterday"}})
    assert r.status_code == 422, r.text
    assert approver.get(f"/api/protocols/{pid}/data").json()[0]["status"] == "submitted"


def test_approval_count_leaves_out_values_already_approved(client, demo_accounts):
    pid = sponsor_draft()
    approver = lock_and_assign(pid, "BGH")
    bgh = site_client(BGH)
    bgh.post(f"/api/studies/{pid}/subjects")
    bgh.post("/api/data/enter", json=_entry(pid, "BGH-001", [(SBP, 130), (DBP, 80)]))
    submit(bgh, pid, "BGH-001")
    rows = {r["field"]: r for r in approver.get(f"/api/protocols/{pid}/data").json()}
    first = approver.post(f"/api/protocols/{pid}/data/approve", json={"observation_ids": [rows[SBP]["id"]]})
    assert first.json() == {"approved": 1}
    both = [rows[SBP]["id"], rows[DBP]["id"]]
    assert approver.post(f"/api/protocols/{pid}/data/approve", json={"observation_ids": both}).json() == {"approved": 1}
    assert approver.post(f"/api/protocols/{pid}/data/approve", json={"observation_ids": both}).json() == {"approved": 0}


def test_partly_approved_visit_stays_editable(client, demo_accounts):
    pid = sponsor_draft()
    approver = lock_and_assign(pid, "BGH")
    bgh = site_client(BGH)
    bgh.post(f"/api/studies/{pid}/subjects")
    bgh.post("/api/data/enter", json=_entry(pid, "BGH-001", [(SBP, 130), (DBP, 80)]))
    submit(bgh, pid, "BGH-001")
    sbp = next(r for r in approver.get(f"/api/protocols/{pid}/data").json() if r["field"] == SBP)
    approver.post(f"/api/protocols/{pid}/data/approve", json={"observation_ids": [sbp["id"]]})

    # The form sends the approved reading back unchanged, or blank.
    for value in (130, None):
        r = bgh.post("/api/data/enter", json=_entry(pid, "BGH-001", [(SBP, value), (DBP, 85)]))
        assert r.status_code == 200
        assert r.json() == {"saved": 1, "approved_unchanged": [f"{SBP}#1"]}
    rows = {r["field"]: r for r in approver.get(f"/api/protocols/{pid}/data").json()}
    assert rows[DBP]["value"] == "85" and rows[SBP]["status"] == "approved"

    # A real change to the approved one is still refused, and nothing saves.
    r = bgh.post("/api/data/enter", json=_entry(pid, "BGH-001", [(SBP, 140), (DBP, 90)]))
    assert r.status_code == 409 and r.json()["detail"]["approved"] == [f"{SBP}#1"]
    rows = {r["field"]: r for r in approver.get(f"/api/protocols/{pid}/data").json()}
    assert rows[DBP]["value"] == "85"


# ----------------------------------------------------------- migrations

def test_percent_in_the_database_password_does_not_break_alembic(monkeypatch):
    url = "postgresql://ecrf:p%40ss@db.example/ecrf"
    monkeypatch.setattr(migrate, "config", replace(config, database_url=url))
    assert migrate.alembic_config().get_main_option("sqlalchemy.url") == url


# ----------------------------------------------------------------- lock

def test_lock_waits_for_a_queued_extraction(client, demo_accounts):
    pid = sponsor_draft()
    login(client, APPROVER)
    client.post(f"/api/protocols/{pid}/review", json={
        "changes": [{"visit": "Week 4", "name": SBP, "status": "approved"}]})
    with db.session() as s:
        jobs.enqueue(s, pid, BUILDER)
    r = client.post(f"/api/protocols/{pid}/lock")
    assert r.status_code == 409 and "queued or running" in r.json()["detail"]
    assert client.get(f"/api/protocols/{pid}/draft").json()["state"] != "locked"


def test_no_version_is_added_after_the_lock(client, demo_accounts):
    pid = sponsor_draft()
    lock_and_assign(pid)
    with db.session() as s:
        p = s.get(Protocol, pid)
        locked = db.latest_version(s, pid).version
        with pytest.raises(db.FormLocked):
            db.save_version(s, p, {}, BUILDER, note="late extraction")
        s.rollback()
        assert db.latest_version(s, pid).version == locked
