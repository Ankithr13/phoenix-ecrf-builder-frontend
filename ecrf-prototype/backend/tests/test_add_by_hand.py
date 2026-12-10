"""Fields and visits the protocol reading missed can be added by hand. They
quote nothing, so they carry the reason given and skip the quote check."""

from conftest import APPROVER, BUILDER, login
from test_lock_sites_data import lock_and_assign, site_client, sponsor_draft


def _draft(c, pid) -> dict:
    return c.get(f"/api/protocols/{pid}/draft").json()


def _field(c, pid, visit, name) -> dict:
    form = next(f for f in _draft(c, pid)["draft"]["forms"] if f["visit"] == visit)
    return next(f for f in form["fields"] if f["name"] == name)


def test_fields_and_visits_can_be_added_by_hand(client, demo_accounts):
    pid = sponsor_draft(approve_everything=False)
    login(client, BUILDER)
    before = _draft(client, pid)["version"]

    r = client.post(f"/api/protocols/{pid}/fields", json={
        "visit": "Week 4", "name": "Pregnancy test", "type": "choice", "choices": ["Negative", "Positive"],
        "reason": "Sponsor standard for women of childbearing potential"})
    assert r.status_code == 200, r.text
    f = _field(client, pid, "Week 4", "Pregnancy test")
    assert f["origin"] == "manual" and f["status"] == "draft" and f["verdict"] == "unchecked"
    assert "Sponsor standard" in f["source"]["quote"]
    assert _draft(client, pid)["version"] == before + 1

    # A visit that is not on the form yet is added with its visit date.
    r = client.post(f"/api/protocols/{pid}/fields", json={
        "visit": "Week 24", "name": "Systolic BP", "type": "integer", "unit": "mmHg", "min": 60, "max": 250,
        "reason": "Extension visit added by amendment 1"})
    assert r.status_code == 200 and r.json()["new_visit"]
    names = [x["name"] for x in next(f for f in _draft(client, pid)["draft"]["forms"] if f["visit"] == "Week 24")["fields"]]
    assert names == ["Visit date", "Systolic BP"]

    bad = [({"visit": "Week 4", "name": "Pregnancy test", "type": "text", "reason": "duplicate name"}, 422),
           ({"visit": "Week 4", "name": "Thing", "type": "text", "reason": "no"}, 422),
           ({"visit": "Week 4", "name": "Thing", "type": "choice", "reason": "no choices given"}, 422),
           ({"visit": "Foundation", "name": "Thing", "type": "text", "reason": "foundation is fixed"}, 422)]
    for body, code in bad:
        assert client.post(f"/api/protocols/{pid}/fields", json=body).status_code == code, body

    hist = client.get(f"/api/protocols/{pid}/form-history").json()
    assert any(h["attribute"] == "added" and h["new_value"] == "Week 24: Systolic BP" for h in hist)

    # A data manager cannot add fields, and nothing can be added once locked.
    dm = site_client(APPROVER)
    assert dm.post(f"/api/protocols/{pid}/fields", json={"visit": "Week 4", "name": "X", "type": "text",
                                                          "reason": "not my job"}).status_code == 403


def test_nothing_is_added_to_a_locked_form(client, demo_accounts):
    pid = sponsor_draft()
    lock_and_assign(pid)
    login(client, BUILDER)
    r = client.post(f"/api/protocols/{pid}/fields", json={"visit": "Week 4", "name": "X", "type": "text",
                                                          "reason": "too late for this"})
    assert r.status_code == 409
