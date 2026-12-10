"""One named approver per protocol's form, a reason on every decision, and
restoring a rejected field. From the client's feedback on the review step."""

from conftest import APPROVER, BGH, BUILDER, login
from sqlalchemy import select
from test_lock_sites_data import SBP, site_client, sponsor_draft

from ecrf.storage import db
from ecrf.storage.models import User

ECG, ECG_RESULT = "ECG Performed", "ECG Result"


def _user_id(email: str) -> int:
    with db.session() as s:
        return s.scalars(select(User).where(User.email == email)).first().id


def _draft(c, pid) -> dict:
    return c.get(f"/api/protocols/{pid}/draft").json()


def _field(c, pid, visit, name) -> dict:
    form = next(f for f in _draft(c, pid)["draft"]["forms"] if f["visit"] == visit)
    return next(f for f in form["fields"] if f["name"] == name)


def _review(c, pid, *changes, **kw):
    return c.post(f"/api/protocols/{pid}/review", json={"changes": list(changes), **kw})


def test_only_the_named_approver_approves_or_rejects(client, demo_accounts):
    pid = sponsor_draft(approve_everything=False)
    builder = site_client(BUILDER)
    login(client, APPROVER)

    r = client.get(f"/api/protocols/{pid}/approver").json()
    assert r["approver"] is None and r["can_set"]
    assert {p["email"] for p in r["candidates"]} >= {BUILDER, APPROVER}
    # The builder cannot name the approver; the data manager can.
    assert builder.put(f"/api/protocols/{pid}/approver", json={"user_id": _user_id(BUILDER)}).status_code == 403
    assert client.put(f"/api/protocols/{pid}/approver", json={"user_id": _user_id(APPROVER)}).status_code == 200
    assert _draft(builder, pid)["approver"]["email"] == APPROVER
    # A site user is not a valid approver.
    assert client.put(f"/api/protocols/{pid}/approver", json={"user_id": _user_id(BGH)}).status_code == 422

    # The builder still edits and flags, but cannot approve or reject.
    assert _review(builder, pid, {"visit": "Week 4", "name": SBP, "unit": "mmHg"}).status_code == 200
    r = _review(builder, pid, {"visit": "Week 4", "name": SBP, "status": "approved"})
    assert r.status_code == 403 and "Only" in r.json()["detail"]
    assert _review(builder, pid, changes=[], action="approve_all_remaining").status_code == 403
    assert _review(builder, pid, {"visit": "Week 12", "name": ECG, "status": "flagged"}).status_code == 200

    # The approver decides, with a reason, but does not edit the field.
    r = _review(client, pid, {"visit": "Week 4", "name": SBP, "status": "approved", "reviewer_note": "Agreed in CRF meeting"})
    assert r.status_code == 200, r.text
    assert _review(client, pid, {"visit": "Week 4", "name": SBP, "unit": "kPa"}).status_code == 403
    assert _field(client, pid, "Week 4", SBP)["status"] == "approved"

    hist = client.get(f"/api/protocols/{pid}/form-history").json()
    assert any(h["attribute"] == "approver" and h["new_value"] == APPROVER for h in hist)
    decision = next(h for h in hist if h["attribute"] == "status" and h["new_value"] == "approved")
    assert decision["by"] == APPROVER and decision["reason"] == "Agreed in CRF meeting"

    # Clearing the approver gives the builder the decisions back.
    assert client.put(f"/api/protocols/{pid}/approver", json={"user_id": None}).status_code == 200
    assert _review(builder, pid, {"visit": "Week 12", "name": ECG, "status": "approved"}).status_code == 200


def test_a_rejected_field_can_be_restored_with_a_reason(client, demo_accounts):
    pid = sponsor_draft(approve_everything=False)
    login(client, BUILDER)
    assert _review(client, pid, {"visit": "Week 12", "name": ECG, "status": "rejected", "reviewer_note": "Not collected here"}).status_code == 200
    assert _field(client, pid, "Week 12", ECG)["status"] == "rejected"
    r = _review(client, pid, {"visit": "Week 12", "name": ECG, "status": "draft", "reviewer_note": "Medical wants it back"})
    assert r.status_code == 200
    assert _field(client, pid, "Week 12", ECG)["status"] == "draft"
    reasons = [h["reason"] for h in client.get(f"/api/protocols/{pid}/form-history").json() if h["attribute"] == "status"]
    assert "Medical wants it back" in reasons and "Not collected here" in reasons
    # The reason is also kept as a comment on the field.
    assert any(c["body"] == "Medical wants it back" for c in client.get(f"/api/protocols/{pid}/comments").json())


def test_an_approver_cannot_clear_a_value_by_sending_null(client, demo_accounts):
    """Null clears a unit, range or choice list, so it is an edit, and an
    approver who is not a builder sends decisions and reasons only."""
    pid = sponsor_draft(approve_everything=False)
    builder = site_client(BUILDER)
    login(client, APPROVER)
    assert client.put(f"/api/protocols/{pid}/approver", json={"user_id": _user_id(APPROVER)}).status_code == 200
    sbp, position = _field(client, pid, "Screening", SBP), _field(client, pid, "Screening", "Position")

    for change in ({"name": SBP, "unit": None}, {"name": SBP, "min": None}, {"name": SBP, "max": None},
                   {"name": "Position", "choices": None}, {"name": SBP, "show_if": None},
                   {"name": SBP, "sdv": None}, {"name": SBP, "status": "approved", "unit": None}):
        r = _review(client, pid, {"visit": "Screening", **change})
        assert r.status_code == 403, (change, r.text)
    after = _field(client, pid, "Screening", SBP)
    assert (after["unit"], after["min"], after["max"], after["status"]) == (sbp["unit"], sbp["min"], sbp["max"], sbp["status"])
    assert _field(client, pid, "Screening", "Position")["choices"] == position["choices"]
    # A decision with a null reason is still only a decision.
    assert _review(client, pid, {"visit": "Screening", "name": SBP, "status": "approved",
                                 "reviewer_note": None}).status_code == 200

    # The builder clears the same values.
    r = _review(builder, pid, {"visit": "Screening", "name": SBP, "unit": None, "min": None, "max": None},
                {"visit": "Screening", "name": "Position", "type": "text", "choices": None})
    assert r.status_code == 200, r.text
    after = _field(builder, pid, "Screening", SBP)
    assert (after["unit"], after["min"], after["max"]) == (None, None, None)
    assert _field(builder, pid, "Screening", "Position")["choices"] is None
