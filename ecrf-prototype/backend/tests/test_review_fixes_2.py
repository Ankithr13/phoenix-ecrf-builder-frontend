"""Fixes from the review of part 2 on dev: pulse pressure read as heart
rate, derived values in the field's own unit, clearing attributes in the
field editor, crossed ranges from the protocol text, guessed ranges and
bulk approval, every query answer kept, and long query text on a
correction."""

from types import SimpleNamespace

from conftest import BUILDER, login
from sqlalchemy import select
from test_hints import DOC
from test_hints import _f as hint_field
from test_lock_sites_data import sponsor_draft
from test_queries import _setup

from ecrf import derive, guess, hints
from ecrf.schema import FieldDef, Source
from ecrf.storage import db
from ecrf.storage.models import Notification, ObservationHistory

SRC = Source(section="7", quote="measured at every visit in the clinic")
DBP = "Diastolic Blood Pressure"


def _f(name, unit=None, type="decimal"):
    return FieldDef(name=name, type=type, unit=unit, source=SRC)


def R(name, value):
    return SimpleNamespace(field_name=name, repeat_num=1, value=value)


# --------------------------------------------------------------- derive

def test_pulse_pressure_is_not_a_heart_rate():
    assert derive.role_of(_f("Pulse Pressure"), derive.INPUTS) is None
    assert derive.role_of(_f("Pulse rate"), derive.INPUTS) == "hr"
    # Pulse pressure listed before heart rate used to feed QTcF.
    fields = {f.name: f for f in [_f("Pulse Pressure", "mmHg"), _f("Heart Rate", "beats/min"),
                                  _f("QT Interval", "ms"), _f("QTcF", "ms")]}
    readings = [R("Pulse Pressure", 40), R("Heart Rate", 60), R("QT Interval", 400), R("QTcF", 400)]
    assert derive.check(fields, readings) == {}


def test_derived_value_is_converted_to_the_field_unit():
    assert derive.in_field_unit("qtcf", 400, "s") == 0.4
    assert derive.in_field_unit("qtcf", 400, "ms") == 400
    assert derive.in_field_unit("map", 100, "kPa") == 13.3322
    assert derive.in_field_unit("qtcf", 400, "furlongs") is None
    fields = {f.name: f for f in [_f("Heart Rate", "beats/min"), _f("QT Interval", "ms"), _f("QTcF", "s")]}
    assert derive.check(fields, [R("Heart Rate", 60), R("QT Interval", 400), R("QTcF", 0.4)]) == {}
    bad = derive.check(fields, [R("Heart Rate", 60), R("QT Interval", 400), R("QTcF", 400)])
    assert bad == {"QTcF#1": "QTcF from qt 400, rr_seconds 1 is 0.4, not 400"}


# --------------------------------------------------------- field editor

def _field(c, pid, name, visit="Week 4"):
    draft = c.get(f"/api/protocols/{pid}/draft").json()["draft"]
    form = next(f for f in draft["forms"] if f["visit"] == visit)
    return next(x for x in form["fields"] if x["name"] == name)


def test_editor_can_clear_a_unit_range_or_choices(client, demo_accounts):
    pid = sponsor_draft(approve_everything=False)
    login(client, BUILDER)
    before = _field(client, pid, DBP)
    assert before["unit"] and before["min"] is not None
    r = client.post(f"/api/protocols/{pid}/review", json={"changes": [
        {"visit": "Week 4", "name": DBP, "unit": None, "min": None}]})
    assert r.status_code == 200
    after = _field(client, pid, DBP)
    assert after["unit"] is None and after["min"] is None
    assert after["max"] == before["max"], "attributes not sent are left alone"

    client.post(f"/api/protocols/{pid}/review", json={"changes": [
        {"visit": "Week 4", "name": "Position", "type": "text", "choices": None}]})
    assert _field(client, pid, "Position")["choices"] is None


# ------------------------------------------------------------ suggestions

def test_protocol_range_must_not_cross_an_existing_limit():
    # The text gives 60 to 250 mmHg; this field already has a minimum of 260.
    f = hint_field("Systolic Blood Pressure", unit="mmHg", lo=260)
    hints.fill(f, DOC)
    assert (f.min, f.max) == (260, None) and f.status == "flagged"


def test_guessed_values_flag_an_unflagged_draft():
    # "Approve all remaining" approves drafts only, so a flagged guess is left
    # for the guessed-range action or a person.
    f = hint_field("Body weight", unit="kg", issue="none")
    assert f.status == "draft"
    guess.fill(f)
    assert f.suggested_from == "heuristic" and (f.min, f.max) == (2, 300)
    assert f.status == "flagged" and f.issue == "missing"


def test_guess_does_not_cross_an_existing_limit():
    f = hint_field("Body weight", unit="kg", lo=500, issue="none")
    guess.fill(f)
    assert f.max is None and "max" not in f.suggested


# ---------------------------------------------------------------- queries

def test_every_answer_is_kept(client, demo_accounts):
    _pid, approver, bgh, row = _setup()
    q = approver.post(f"/api/data/{row['id']}/queries", json={"text": "Please check this value"}).json()
    bgh.post(f"/api/queries/{q['id']}/answer", json={"text": "Checked, it is right"})
    r = bgh.post(f"/api/queries/{q['id']}/answer", json={"text": "Rechecked the source, it was 138", "new_value": 138})
    assert r.status_code == 200
    answers = r.json()["answers"]
    assert [a["text"] for a in answers] == ["Checked, it is right", "Rechecked the source, it was 138"]
    assert [a["new_value"] for a in answers] == [None, "138"]
    assert r.json()["answer_text"] == "Rechecked the source, it was 138"


def test_correction_works_with_a_long_query(client, demo_accounts):
    _pid, approver, bgh, row = _setup()
    text = "Please check the source document. " * 29  # just under the 1,000 character limit
    q = approver.post(f"/api/data/{row['id']}/queries", json={"text": text}).json()
    r = bgh.post(f"/api/queries/{q['id']}/answer", json={"text": "Corrected", "new_value": 138})
    assert r.status_code == 200
    with db.session() as s:
        reason = s.scalars(select(ObservationHistory.reason).order_by(ObservationHistory.id.desc())).first()
    assert reason.startswith(f"query {q['id']}: Please check") and len(reason) <= 500
    # The notifications that copy the query text fit their column too.
    with db.session() as s:
        bodies = s.scalars(select(Notification.body).where(Notification.query_id == q["id"])).all()
    assert bodies and all(len(b) <= 1000 for b in bodies)


def test_a_choice_field_without_choices_can_still_be_rejected(client, demo_accounts):
    # Review: extraction allows a choice field with no answer list, and
    # rejecting it returned 422, so the field blocked the lock for good.
    from ecrf.storage.models import Protocol
    pid = sponsor_draft(approve_everything=False)
    with db.session() as s:
        v = db.latest_version(s, pid)
        content = dict(v.content)
        form = next(f for f in content["forms"] if f["visit"] == "Week 4")
        base = {k: v for k, v in form["fields"][0].items() if k not in ("origin", "cdash", "domain")}
        form["fields"].append({**base, "name": "Smoking status", "type": "choice", "choices": None,
                               "status": "flagged", "issue": "missing"})
        db.save_version(s, s.get(Protocol, pid), content, "test")
        s.commit()
    login(client, BUILDER)
    r = client.post(f"/api/protocols/{pid}/review", json={"changes": [
        {"visit": "Week 4", "name": "Smoking status", "status": "rejected"}]})
    assert r.status_code == 200, r.text
    assert _field(client, pid, "Smoking status")["status"] == "rejected"
    # Keeping it still needs an answer list.
    r = client.post(f"/api/protocols/{pid}/review", json={"changes": [
        {"visit": "Week 4", "name": "Smoking status", "status": "approved"}]})
    assert r.status_code == 422
