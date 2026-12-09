"""Progressive display ("show only when"), across visits too, and the SDV flag."""

from conftest import BUILDER, login
from sqlalchemy import select
from test_lock_sites_data import lock_and_assign, sponsor_draft

from ecrf.checks import builtin
from ecrf.schema import DraftECRF, FieldDef, ShowIf, Source, VisitForm
from ecrf.storage import db
from ecrf.storage.models import EditCheck

ECG, ECG_RESULT = "ECG Performed", "ECG Result"


def _draft(c, pid) -> dict:
    return c.get(f"/api/protocols/{pid}/draft").json()


def _field(c, pid, visit, name) -> dict:
    form = next(f for f in _draft(c, pid)["draft"]["forms"] if f["visit"] == visit)
    return next(f for f in form["fields"] if f["name"] == name)


def _review(c, pid, *changes, **kw):
    return c.post(f"/api/protocols/{pid}/review", json={"changes": list(changes), **kw})


def _f(name, type_, code=None) -> FieldDef:
    return FieldDef(name=name, type=type_, cdash=code, status="approved", field_id=name,
                    source=Source(section="1", quote="a quote long enough to pass"))


def test_progressive_display_and_sdv(client, demo_accounts):
    pid = sponsor_draft(approve_everything=False)
    login(client, BUILDER)
    ecg = _field(client, pid, "Screening", ECG)
    cond = {"field_id": ecg["field_id"], "equals": "Yes"}
    r = _review(client, pid, {"visit": "Screening", "name": ECG_RESULT, "show_if": cond, "sdv": True})
    assert r.status_code == 200, r.text
    f = _field(client, pid, "Screening", ECG_RESULT)
    assert f["show_if"] == cond and f["sdv"] is True

    sex = _field(client, pid, "Screening", "Sex")
    for bad in ({"field_id": ecg["field_id"], "equals": "Maybe"},       # not an answer it can take
                {"field_id": f["field_id"], "equals": "Normal"},         # itself
                {"field_id": "nope", "equals": "Yes"}):                  # not on the form
        assert _review(client, pid, {"visit": "Screening", "name": ECG_RESULT, "show_if": bad}).status_code == 422
    assert _review(client, pid, {"visit": "Screening", "name": "Sex", "show_if": {"field_id": sex["field_id"], "equals": "Male"}}).status_code == 422

    # Clearing it, then setting it again.
    assert _review(client, pid, {"visit": "Screening", "name": ECG_RESULT, "show_if": {"field_id": "", "equals": ""}}).status_code == 200
    assert _field(client, pid, "Screening", ECG_RESULT)["show_if"] is None
    assert _review(client, pid, {"visit": "Screening", "name": ECG_RESULT, "show_if": cond}).status_code == 200

    # At lock, the required check on a conditional field becomes conditional too.
    _review(client, pid, changes=[], action="approve_all_remaining")
    lock_and_assign(pid)
    with db.session() as s:
        req = [c for c in s.scalars(select(EditCheck).where(EditCheck.protocol_id == pid, EditCheck.code == "REQ"))
               if f["field_id"] in c.field_ids]
    assert len(req) == 1 and req[0].type == "conditional"
    assert req[0].logic == {"if_field": ecg["field_id"], "equals": "Yes", "then_required": [f["field_id"]]}

    hist = client.get(f"/api/protocols/{pid}/form-history?field_id={f['field_id']}").json()
    assert any(h["attribute"] == "show_if" and h["new_value"] == f"when {ECG} is Yes" for h in hist)


def test_conditional_required_passes_while_hidden():
    from ecrf.checks.engine import Answer, Context, evaluate

    ctrl, dep = _f("ECG Performed", "boolean"), _f("ECG Result", "text")
    dep.required, dep.show_if = True, ShowIf(field_id=ctrl.field_id, equals="Yes")
    form = VisitForm(visit="Screening", fields=[ctrl, dep])
    spec = builtin._required_check(DraftECRF(protocol_id=1, protocol_hash="x", backend="m", model="m", forms=[form]), form, dep)

    class C:
        code, type, logic, field_ids, message, severity = spec.code, spec.type, spec.logic, spec.field_ids, spec.message, spec.severity

    assert evaluate(C, Context(answers={ctrl.field_id: [Answer("No")]})) is None
    assert evaluate(C, Context(answers={ctrl.field_id: [Answer("Yes")]})) is not None


def test_show_if_can_depend_on_another_visit(client, demo_accounts):
    pid = sponsor_draft(approve_everything=False)
    login(client, BUILDER)
    ecg = _field(client, pid, "Screening", ECG)
    cond = {"field_id": ecg["field_id"], "equals": "Yes"}
    r = _review(client, pid, {"visit": "Week 12", "name": ECG_RESULT, "show_if": cond})
    assert r.status_code == 200, r.text
    _review(client, pid, changes=[], action="approve_all_remaining")
    lock_and_assign(pid)
    week12 = _field(client, pid, "Week 12", ECG_RESULT)
    with db.session() as s:
        req = [c for c in s.scalars(select(EditCheck).where(EditCheck.protocol_id == pid, EditCheck.code == "REQ"))
               if week12["field_id"] in c.field_ids]
    assert req[0].type == "conditional" and req[0].logic["if_field"] == ecg["field_id"]
    r = client.get(f"/api/protocols/{pid}/pdf/blank")
    assert r.status_code == 200


def test_the_model_cannot_set_a_condition_or_sdv(client, demo_accounts):
    pid = sponsor_draft(approve_everything=False)
    login(client, BUILDER)
    fields = [f for form in _draft(client, pid)["draft"]["forms"] for f in form["fields"]]
    assert fields and all(f["show_if"] is None and f["sdv"] is False for f in fields)
