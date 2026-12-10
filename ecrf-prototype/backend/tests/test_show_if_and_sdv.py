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


def test_a_loop_of_any_length_is_refused(client, demo_accounts):
    """A on B, B on C, C on A would hide all three for good, across visits too."""
    pid = sponsor_draft(approve_everything=False)
    login(client, BUILDER)
    ecg, result = _field(client, pid, "Screening", ECG), _field(client, pid, "Screening", ECG_RESULT)
    ecg12 = _field(client, pid, "Week 12", ECG)
    assert _review(client, pid, {"visit": "Screening", "name": ECG_RESULT,
                                 "show_if": {"field_id": ecg["field_id"], "equals": "Yes"}}).status_code == 200
    assert _review(client, pid, {"visit": "Screening", "name": ECG,
                                 "show_if": {"field_id": ecg12["field_id"], "equals": "Yes"}}).status_code == 200
    r = _review(client, pid, {"visit": "Week 12", "name": ECG,
                              "show_if": {"field_id": result["field_id"], "equals": "Normal"}})
    assert r.status_code == 422 and "depends" in r.json()["detail"]
    assert _field(client, pid, "Week 12", ECG)["show_if"] is None
    # The same loop closed within one save is refused too, whatever the order.
    r = _review(client, pid, {"visit": "Screening", "name": ECG, "show_if": {"field_id": "", "equals": ""}},
                {"visit": "Week 12", "name": ECG, "show_if": {"field_id": result["field_id"], "equals": "Normal"}},
                {"visit": "Screening", "name": ECG, "show_if": {"field_id": ecg12["field_id"], "equals": "Yes"}})
    assert r.status_code == 422
    # A chain that does not loop back is fine.
    assert _review(client, pid, {"visit": "Week 12", "name": ECG_RESULT,
                                 "show_if": {"field_id": result["field_id"], "equals": "Normal"}}).status_code == 200


def test_a_controlling_field_keeps_the_answer_its_dependents_need(client, demo_accounts):
    pid = sponsor_draft(approve_everything=False)
    login(client, BUILDER)
    position = _field(client, pid, "Screening", "Position")
    cond = {"field_id": position["field_id"], "equals": "Seated"}
    assert _review(client, pid, {"visit": "Screening", "name": ECG_RESULT, "show_if": cond}).status_code == 200

    for change in ({"choices": ["Sitting", "Supine"]},       # the answer it needs is gone
                   {"type": "text", "choices": None},          # cannot control anything any more
                   {"status": "rejected"}):                    # off the form
        r = _review(client, pid, {"visit": "Screening", "name": "Position", **change})
        assert r.status_code == 422, (change, r.text)
        assert "Position controls when ECG Result (Screening) is shown" in r.json()["detail"]
    after = _field(client, pid, "Screening", "Position")
    assert (after["type"], after["choices"], after["status"]) == ("choice", position["choices"], "draft")

    # Keeping the answer, or renaming the field, leaves the condition intact:
    # it binds to the field's id, not its name.
    assert _review(client, pid, {"visit": "Screening", "name": "Position",
                                 "choices": ["Seated", "Supine", "Standing"]}).status_code == 200
    assert _review(client, pid, {"visit": "Screening", "name": "Position", "new_name": "BP Position"}).status_code == 200
    assert _field(client, pid, "Screening", ECG_RESULT)["show_if"] == cond

    # A rejected field cannot become a controlling field.
    assert _review(client, pid, {"visit": "Screening", "name": "Sex", "status": "rejected"}).status_code == 200
    sex = _field(client, pid, "Screening", "Sex")
    r = _review(client, pid, {"visit": "Screening", "name": "QTcF Interval",
                              "show_if": {"field_id": sex["field_id"], "equals": "Male"}})
    assert r.status_code == 422 and "rejected" in r.json()["detail"]

    # Rejecting the dependent field in the same save, in either order, is allowed.
    r = _review(client, pid, {"visit": "Screening", "name": "BP Position", "status": "rejected"},
                {"visit": "Screening", "name": ECG_RESULT, "status": "rejected"})
    assert r.status_code == 200, r.text
