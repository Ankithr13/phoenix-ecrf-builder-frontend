"""Sprint 3, stage 5: submit, edit checks, system queries, completion status."""

import os

import pytest
import yaml
from alembic import command
from conftest import BGH, BUILDER, login
from sqlalchemy import create_engine, insert, select
from sqlalchemy.orm import Session
from test_lock_sites_data import (
    SBP,
    entry,
    lock_and_assign,
    people,
    site_client,
    sponsor_draft,
    submit,
)

from ecrf import foundation
from ecrf.checks import builtin, engine, run
from ecrf.config import config
from ecrf.schema import DraftECRF, FieldDef, Source, VisitForm
from ecrf.storage import db, migrate
from ecrf.storage.models import EditCheck, Observation, Organisation, Protocol

SRC = Source(section="1", quote="a quote that is long enough to pass")


def _f(name, type_="decimal", code=None, **kw):
    return FieldDef(name=name, type=type_, cdash=code, source=SRC, status="approved", **kw)


def _draft(*visits):
    forms = [foundation.form()]
    for visit, fields in visits:
        forms.append(VisitForm(visit=visit, fields=[foundation.visit_date(), *fields]))
    for f in forms[0].fields:
        f.status = "approved"
    return DraftECRF(protocol_id=1, protocol_hash="x", backend="t", model="t", forms=forms)


def _fails(draft, code, answers):
    """Which checks with this code fail for these (visit, name) answers."""
    ctx = run.context_from(draft, {(v, n, 1): (val, "value") for (v, n), val in answers.items()})
    return [hit for spec in builtin.specs(draft) if spec.code == code and (hit := engine.evaluate(spec, ctx))]


def _site():
    """A locked sample assigned to Boston General, with one patient."""
    pid = sponsor_draft()
    dm = lock_and_assign(pid, "BGH")
    bgh = site_client(BGH)
    bgh.post(f"/api/studies/{pid}/subjects", json={"birth_year": 1970, "sex": "Male"})
    return pid, dm, bgh


# ----------------------------------------------------------------- submit

def test_submit_moves_draft_to_submitted_and_runs_checks(client, demo_accounts):
    pid, dm, bgh = _site()
    assert bgh.post("/api/data/submit", json={"protocol_id": pid, "subject_id": "BGH-001", "visit": "Week 4"}).status_code == 422
    bgh.post("/api/data/enter", json=entry(pid, "BGH-001", 130))
    assert bgh.get(f"/api/protocols/{pid}/data").json()[0]["status"] == "draft"
    assert dm.get(f"/api/protocols/{pid}/data").json() == []
    r = submit(bgh, pid, "BGH-001")
    assert r["submitted"] == 1 and any(q["code"] == "EC-005" for q in r["queries"]), "no visit date was entered"
    assert dm.get(f"/api/protocols/{pid}/data").json()[0]["status"] == "submitted"
    # Permission: the data manager cannot submit a site's data.
    assert dm.post("/api/data/submit", json={"protocol_id": pid, "subject_id": "BGH-001", "visit": "Week 4"}).status_code == 403


def test_builtin_format_check_is_hard(client, demo_accounts):
    pid, dm, bgh = _site()
    codes = {c["code"]: c for c in dm.get(f"/api/protocols/{pid}/checks").json()}
    assert codes["FMT"]["severity"] == "hard" and codes["FMT"]["origin"] == "builtin"
    # A date field holding something else is refused at the save, and nothing is stored.
    bad = entry(pid, "BGH-001", "not a date", visit="Foundation", field="Consent date")
    assert bgh.post("/api/data/enter", json=bad).status_code == 422
    assert bgh.get(f"/api/protocols/{pid}/data").json() == []
    good = entry(pid, "BGH-001", "2026-01-15", visit="Foundation", field="Consent date")
    assert bgh.post("/api/data/enter", json=good).status_code == 200
    version = entry(pid, "BGH-001", "V1.0", visit="Foundation", field="Consent version")
    assert bgh.post("/api/data/enter", json=version).status_code == 200
    # Simulate a draft saved before the invalid date was caught at entry.
    with db.session() as s:
        date = s.scalars(select(Observation).where(
            Observation.protocol_id == pid, Observation.field_name == "Consent date")).one()
        date.value_text = "not a date"
    body = {"protocol_id": pid, "subject_id": "BGH-001", "visit": "Foundation"}
    r = bgh.post("/api/data/submit", json=body)
    assert r.status_code == 422
    assert r.json()["detail"]["errors"] == {"Consent date#1": "Consent date must be a valid date."}
    rows = bgh.get(f"/api/protocols/{pid}/data").json()
    assert {row["field"]: (row["value"], row["status"]) for row in rows} == {
        "Consent date": ("not a date", "draft"), "Consent version": ("V1.0", "draft"),
    }
    assert dm.get(f"/api/protocols/{pid}/data").json() == []
    assert bgh.post("/api/data/enter", json=good).status_code == 200
    r = bgh.post("/api/data/submit", json=body)
    assert r.status_code == 200 and r.json()["submitted"] == 2


def test_legacy_custom_format_check_is_hidden_and_does_not_block_entry(client, demo_accounts):
    pid, dm, bgh = _site()
    draft = dm.get(f"/api/protocols/{pid}/draft").json()
    field = next(f for fm in draft["draft"]["forms"] if fm["visit"] == "Foundation"
                 for f in fm["fields"] if f["name"] == "Consent version")
    with db.session() as s:
        s.add(EditCheck(
            protocol_id=pid, code="CUSTOM-1", form="Foundation", field_ids=[field["field_id"]], type="format",
            logic={"kind": "pattern", "pattern": "LEGACY"}, message="Expected the legacy format",
            severity="hard", owner="DM", origin="custom", form_version=draft["version"],
        ))

    rows = dm.get(f"/api/protocols/{pid}/checks").json()
    assert rows and all(row["origin"] == "builtin" for row in rows)
    r = bgh.post("/api/data/enter", json=entry(pid, "BGH-001", "V1.0", visit="Foundation", field="Consent version"))
    assert r.status_code == 200, r.text
    assert submit(bgh, pid, "BGH-001", visit="Foundation")["submitted"] == 1


def test_upgrade_reenables_disabled_builtin_checks_only(tmp_path):
    url = f"sqlite:///{tmp_path / 'old-checks.db'}"
    cfg = migrate.alembic_config()
    cfg.set_main_option("sqlalchemy.url", url)
    command.upgrade(cfg, "0023")
    engine = create_engine(url)
    try:
        with Session(engine) as s, s.begin():
            org = s.scalars(select(Organisation).where(Organisation.code == "PHX")).one()
            # A Core insert names only these columns, so the model may have
            # columns that later migrations add.
            protocol_id = s.execute(insert(Protocol.__table__).values(
                name="Legacy study", filename="sample.pdf", text_hash="test", normalised="test",
                sections=[], pages=1, tokens_estimate=1, uploaded_by="test", org_id=org.id,
            )).inserted_primary_key[0]
            for code, origin, enabled in (
                ("EC-006", "builtin", False),
                ("FMT", "builtin", True),
                ("CUSTOM-1", "custom", False),
                ("CUSTOM-2", "custom", True),
            ):
                s.add(EditCheck(
                    protocol_id=protocol_id, code=code, field_ids=[], type="range", logic={},
                    message="Test check", severity="soft", owner="DM", enabled=enabled, origin=origin, form_version=1,
                ))
        command.upgrade(cfg, "head")
        with Session(engine) as s:
            assert dict(s.execute(select(EditCheck.code, EditCheck.enabled)).all()) == {
                "EC-006": True, "FMT": True, "CUSTOM-1": False, "CUSTOM-2": True,
            }
    finally:
        engine.dispose()


def test_soft_check_raises_system_query_once(client, demo_accounts):
    pid, dm, bgh = _site()
    r = bgh.post("/api/data/enter", json=entry(pid, "BGH-001", 400))
    assert r.status_code == 200, "out of range is saved; checks never overwrite data"
    first = [q for q in submit(bgh, pid, "BGH-001")["queries"] if q["code"] == "EC-006"]
    assert len(first) == 1
    q = next(x for x in dm.get("/api/queries").json() if x["check_code"] == "EC-006")
    assert q["raised_by"] == "system" and q["status"] == "open" and q["about"] == "value" and q["value"] == "400"
    assert "outside the expected range" in q["text"]
    assert submit(bgh, pid, "BGH-001")["queries"] == [], "no second query while one is live"
    row = dm.get(f"/api/protocols/{pid}/data").json()[0]
    assert row["open_query_count"] == 1
    assert dm.post(f"/api/protocols/{pid}/data/approve", json={"observation_ids": [row["id"]]}).status_code == 409


def test_system_query_auto_answers_when_fixed(client, demo_accounts):
    pid, dm, bgh = _site()
    bgh.post("/api/data/enter", json=entry(pid, "BGH-001", 400))
    submit(bgh, pid, "BGH-001")
    assert bgh.post("/api/data/enter", json=entry(pid, "BGH-001", 140, reason="typing slip")).status_code == 200
    q = next(x for x in dm.get("/api/queries").json() if x["check_code"] == "EC-006")
    assert q["status"] == "answered" and q["answer_text"] == run.AUTO_ANSWER and q["answered_by"] == "system"
    assert q["can_close"] is True, "left for the data manager to close"
    row = dm.get(f"/api/protocols/{pid}/data").json()[0]
    assert dm.post(f"/api/protocols/{pid}/data/approve", json={"observation_ids": [row["id"]]}).status_code == 409
    assert dm.post(f"/api/queries/{q['id']}/close", json={"reason": "settled"}).status_code == 200
    assert dm.post(f"/api/protocols/{pid}/data/approve", json={"observation_ids": [row["id"]]}).status_code == 200
    # Broken again: the check raises afresh once the old query is closed.
    dm.post(f"/api/data/{row['id']}/queries", json={"text": "re-check"})
    bgh.post("/api/data/enter", json=entry(pid, "BGH-001", 500, reason="re-measured"))
    assert any(x["check_code"] == "EC-006" and x["status"] == "open" for x in dm.get("/api/queries").json())


def test_closed_system_query_stays_closed_until_its_value_changes(client, demo_accounts):
    pid, dm, bgh = _site()
    bgh.post("/api/data/enter", json=entry(pid, "BGH-001", 400))
    submit(bgh, pid, "BGH-001")
    q = next(x for x in dm.get("/api/queries").json() if x["check_code"] == "EC-006")
    assert dm.post(f"/api/queries/{q['id']}/close", json={"reason": "confirmed with the site"}).status_code == 200
    # Editing another value on the visit does not ask again about this one.
    bgh.post("/api/data/enter", json=entry(pid, "BGH-001", 5, field="HbA1c"))
    assert not [x for x in submit(bgh, pid, "BGH-001")["queries"] if x["code"] == "EC-006"]
    assert not [x for x in dm.get("/api/queries").json() if x["check_code"] == "EC-006" and x["status"] == "open"]
    # A new value is a new question.
    bgh.post("/api/data/enter", json=entry(pid, "BGH-001", 500, reason="re-measured"))
    assert [x for x in dm.get("/api/queries").json() if x["check_code"] == "EC-006" and x["status"] == "open"]


def test_edit_after_submit_requires_reason(client, demo_accounts):
    pid, dm, bgh = _site()
    bgh.post("/api/data/enter", json=entry(pid, "BGH-001", 130))
    assert bgh.post("/api/data/enter", json=entry(pid, "BGH-001", 131)).status_code == 200, "a draft needs no reason"
    submit(bgh, pid, "BGH-001")
    assert bgh.post("/api/data/enter", json=entry(pid, "BGH-001", 132)).status_code == 422
    assert bgh.post("/api/data/enter", json=entry(pid, "BGH-001", 132, reason="no")).status_code == 422, "too short"
    assert bgh.post("/api/data/enter", json=entry(pid, "BGH-001", 132, reason="re-read the chart")).status_code == 200
    row = dm.get(f"/api/protocols/{pid}/data").json()[0]
    hist = dm.get(f"/api/protocols/{pid}/data/{row['id']}/history").json()
    assert hist[-1]["reason"] == "re-read the chart" and hist[-1]["old_value"] == "131"
    assert row["status"] == "submitted"


def test_not_done_requires_reason_and_permission_on_field(client, demo_accounts):
    pid = sponsor_draft()
    b = site_client(BUILDER)
    assert b.post(f"/api/protocols/{pid}/review", json={"changes": [
        {"visit": "Week 4", "name": "HbA1c", "allow_unknown": True}]}).status_code == 200
    dm = lock_and_assign(pid, "BGH")
    bgh = site_client(BGH)
    bgh.post(f"/api/studies/{pid}/subjects")

    def post(field, **reading):
        return bgh.post("/api/data/enter", json={"protocol_id": pid, "subject_id": "BGH-001", "visit": "Week 4",
                                                 "readings": [{"field_name": field, **reading}]})

    assert post(SBP, completion_status="not_done", completion_reason="refused").status_code == 422, "not allowed here"
    assert post("HbA1c", completion_status="unknown").status_code == 422, "needs a reason"
    assert post("HbA1c", completion_status="unknown", completion_reason="monitor off", value=70).status_code == 422
    assert post("HbA1c", completion_status="unknown", completion_reason="monitor off").status_code == 200
    submit(bgh, pid, "BGH-001")
    row = next(r for r in dm.get(f"/api/protocols/{pid}/data").json() if r["field"] == "HbA1c")
    # A field marked unknown is answered, so nothing asks for it again.
    warnings = bgh.post("/api/data/validate", json={"protocol_id": pid, "subject_id": "BGH-001", "visit": "Week 4",
                                                    "readings": []}).json()["warnings"]
    assert not [w for w in warnings if w["field"] == "HbA1c"]
    assert row["completion_status"] == "unknown" and row["value"] == "Unknown: monitor off"
    # Procedures allow Not done by default; a measurement does not.
    fields = {f["name"]: f for f in dm.get(f"/api/protocols/{pid}/draft").json()["draft"]["forms"][1]["fields"]}
    assert fields["ECG Performed"]["allow_not_done"] is True and fields[SBP]["allow_not_done"] is False


# ------------------------------------------------------------ the checks

def test_builtin_checks_bind_by_cdash_code():
    draft = _draft(("Day 1", [_f("Top number", "integer", "SYSBP"), _f("Bottom number", "integer", "DIABP")]))
    assert _fails(draft, "EC-007", {("Day 1", "Top number"): 80, ("Day 1", "Bottom number"): 90})
    assert not _fails(draft, "EC-007", {("Day 1", "Top number"): 120, ("Day 1", "Bottom number"): 80})
    # Not on the form, no check.
    assert not [s for s in builtin.specs(_draft(("Day 1", []))) if s.code == "EC-007"]
    hard = {s.severity for s in builtin.specs(draft) if s.type == "format"}
    soft = {s.severity for s in builtin.specs(draft) if s.type != "format"}
    assert hard == {"hard"} and soft == {"soft"}


def test_ec_001():
    d = _draft()
    assert _fails(d, "EC-001", {})
    assert not _fails(d, "EC-001", {("Foundation", "Year of birth"): 1970})


def test_ec_002():
    d = _draft()
    a = {("Foundation", "Consent date"): "2026-03-01"}
    assert _fails(d, "EC-002", {**a, ("Foundation", "Year of birth"): 2026})
    assert not _fails(d, "EC-002", {**a, ("Foundation", "Year of birth"): 1970})


def test_ec_003():
    d = _draft(("Day 1", []))
    assert _fails(d, "EC-003", {("Foundation", "Consent date"): "2026-03-02", ("Day 1", "Visit date"): "2026-03-01"})
    assert not _fails(d, "EC-003", {("Foundation", "Consent date"): "2026-03-01", ("Day 1", "Visit date"): "2026-03-01"})


def test_ec_004():
    d = _draft(("Day 1", [_f("Weight", code="WEIGHT")]))
    assert _fails(d, "EC-004", {("Foundation", "Eligible"): "No", ("Day 1", "Weight"): 70})
    assert not _fails(d, "EC-004", {("Foundation", "Eligible"): "No"})
    assert not _fails(d, "EC-004", {("Foundation", "Eligible"): "Yes", ("Day 1", "Weight"): 70})


def test_ec_005():
    d = _draft(("Day 1", []))
    assert _fails(d, "EC-005", {})
    assert not _fails(d, "EC-005", {("Day 1", "Visit date"): "2026-03-01"})


def test_ec_006():
    d = _draft(("Day 1", [_f("SBP", "integer", "SYSBP", min=60, max=250), _f("No range", "integer")]))
    assert _fails(d, "EC-006", {("Day 1", "SBP"): 300})
    assert not _fails(d, "EC-006", {("Day 1", "SBP"): 120})
    assert not [s for s in builtin.specs(d) if s.code == "EC-006" and "No range" in s.message]


def test_ec_007():
    d = _draft(("Day 1", [_f("Systolic", "integer", "SYSBP"), _f("Diastolic", "integer", "DIABP")]))
    assert _fails(d, "EC-007", {("Day 1", "Systolic"): 80, ("Day 1", "Diastolic"): 80})
    assert not _fails(d, "EC-007", {("Day 1", "Systolic"): 120})


def test_ec_007_compares_every_pair_of_readings():
    # Review: only the first pair was compared, so a bad second reading passed.
    d = _draft(("Day 1", [_f("Systolic", "integer", "SYSBP", repeats=3), _f("Diastolic", "integer", "DIABP", repeats=3)]))
    sbp, dbp = (next(f.field_id for f in d.forms[1].fields if f.name == n) for n in ("Systolic", "Diastolic"))
    spec = next(s for s in builtin.specs(d) if s.code == "EC-007")

    def hit(readings):
        ctx = run.context_from(d, {("Day 1", n, rep): (v, "value") for (n, rep), v in readings.items()})
        return engine.evaluate(spec, ctx)

    ok = {("Systolic", 1): 120, ("Diastolic", 1): 80, ("Systolic", 2): 118, ("Diastolic", 2): 78}
    assert hit(ok) is None
    bad = {**ok, ("Systolic", 2): 75, ("Diastolic", 2): 82}
    h = hit(bad)
    assert h is not None and h.field_id == dbp and h.repeat == 2, "the failing reading, not the first"
    # One systolic against three diastolic readings: each one is compared.
    assert hit({("Systolic", 1): 120, ("Diastolic", 1): 80, ("Diastolic", 2): 85, ("Diastolic", 3): 125}).repeat == 3
    assert sbp


def test_ec_008():
    d = _draft(("Day 1", [_f("AE start", "date", "AESTDTC"), _f("AE end", "date", "AEENDTC")]))
    assert _fails(d, "EC-008", {("Day 1", "AE start"): "2026-03-02", ("Day 1", "AE end"): "2026-03-01"})
    assert not _fails(d, "EC-008", {("Day 1", "AE start"): "2026-03-01", ("Day 1", "AE end"): "2026-03-01"})


def test_ec_009():
    d = _draft(("Day 1", [_f("Serious", "boolean", "AESER"), _f("Hospitalised", "boolean", "AESHOSP")]))
    assert _fails(d, "EC-009", {("Day 1", "Serious"): "Yes"})
    assert not _fails(d, "EC-009", {("Day 1", "Serious"): "Yes", ("Day 1", "Hospitalised"): "Yes"})
    assert not _fails(d, "EC-009", {("Day 1", "Serious"): "No"})


def test_ec_010():
    d = _draft(("Day 1", [_f("Med start", "date", "CMSTDTC"), _f("Med stop", "date", "CMENDTC")]))
    assert _fails(d, "EC-010", {("Day 1", "Med start"): "2026-03-02", ("Day 1", "Med stop"): "2026-03-01"})
    assert not _fails(d, "EC-010", {("Day 1", "Med start"): "2026-03-01", ("Day 1", "Med stop"): "2026-03-02"})


@pytest.mark.skip(reason="EC-011, administration without a visit, needs an intervention form this system does not model")
def test_ec_011():
    pass


def test_ec_012():
    d = _draft(("End", [_f("Completion status", "choice", choices=["Completed"]), _f("Completion date", "date"),
                        _f("Completion reason", "text")]))
    assert _fails(d, "EC-012", {("End", "Completion status"): "Completed"})
    assert _fails(d, "EC-012", {("End", "Completion status"): "Completed", ("End", "Completion date"): "2026-03-01"})
    assert not _fails(d, "EC-012", {("End", "Completion status"): "Completed", ("End", "Completion date"): "2026-03-01",
                                    ("End", "Completion reason"): "finished"})
    assert not _fails(d, "EC-012", {})


def test_not_done_counts_as_answered_for_required():
    d = _draft(("Day 1", []))
    ctx = run.context_from(d, {("Day 1", "Visit date", 1): (None, "not_done")})
    spec = next(s for s in builtin.specs(d) if s.code == "EC-005")
    assert engine.evaluate(spec, ctx) is None


def test_lab_reference_rows_all_have_source(client, demo_accounts):
    with open(os.path.join(config.data_dir, "lab_reference_ranges.yaml")) as f:
        rows = yaml.safe_load(f)["analytes"]
    assert 0 < len(rows) <= 20
    for row in rows:
        assert row["source"].startswith("https://"), row["name"]
        assert row["status"] == "unconfirmed", row["name"]
        assert row["unit"] and row["low"] < row["high"], row["name"]
    login(client, BUILDER)
    assert client.get("/api/protocols/library/lab-ranges").json()[0]["name"] == rows[0]["name"]


def test_filters_return_expected_subjects(client, demo_accounts):
    pid, dm, bgh = _site()
    bgh.post(f"/api/studies/{pid}/subjects")
    bgh.post(f"/api/studies/{pid}/subjects")
    bgh.post("/api/data/enter", json=entry(pid, "BGH-001", 130))              # draft
    bgh.post("/api/data/enter", json=entry(pid, "BGH-002", 400))              # submitted, out of range
    submit(bgh, pid, "BGH-002")

    def codes(**params):
        return [x["code"] for x in bgh.get(f"/api/studies/{pid}/subjects", params=params).json()]

    assert codes() == ["BGH-001", "BGH-002", "BGH-003"]
    assert codes(status="draft") == ["BGH-001"]
    assert codes(status="submitted") == ["BGH-002"]
    assert codes(status="approved") == []
    assert codes(visit="Week 4") == ["BGH-001", "BGH-002"]
    assert codes(visit="Day 1") == []
    assert codes(open_queries=True) == ["BGH-002"]
    assert codes(needs_signoff=True) == []
    # Close what the checks raised, approve, and the visit is ready for sign-off.
    for q in people(dm.get("/api/queries").json()) + dm.get("/api/queries").json():
        dm.post(f"/api/queries/{q['id']}/close", json={"reason": "settled"})
    row = dm.get(f"/api/protocols/{pid}/data").json()[0]
    assert dm.post(f"/api/protocols/{pid}/data/approve", json={"observation_ids": [row["id"]]}).status_code == 200
    assert codes(needs_signoff=True) == ["BGH-002"]
    # A sponsor never sees a draft, in the list or by filter.
    assert [x["code"] for x in dm.get(f"/api/studies/{pid}/subjects", params={"status": "draft"}).json()] == []
