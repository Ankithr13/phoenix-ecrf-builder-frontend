"""End to end against the mock backend. No network, no key, no GPU.
conftest.py sets the backend and a temporary database before this imports."""

from conftest import APPROVER, BUILDER, login
from test_lock_sites_data import add_endpoint


def test_full_flow(client, demo_accounts):
    c = client
    login(c, BUILDER)
    if True:
        pid = c.post("/api/protocols/sample").json()["id"]
        extracted = c.post(f"/api/protocols/{pid}/extract").json()
        summary = extracted["summary"]
        assert summary["rejected"] == 1 and summary["approximate"] == 1 and summary["flagged"] == 1

        draft = c.get(f"/api/protocols/{pid}/draft").json()["draft"]
        assert draft["rejections"][0]["name"] == "Heart Rate"
        w4 = next(f for f in draft["forms"] if f["visit"] == "Week 4")
        sys_bp = next(f for f in w4["fields"] if f["name"] == "Systolic Blood Pressure")
        assert sys_bp["issue"] == "conflicting" and sys_bp["cdash"] == "SYSBP"

        r = c.post(f"/api/protocols/{pid}/review", json={
            "changes": [{"visit": "Week 4", "name": "Systolic Blood Pressure",
                         "status": "approved", "max": 220}]})
        assert r.json()["version"] == extracted["version"] + 1

        # Entering data is a site's job; a sponsor account is refused outright.
        r = c.post("/api/data/validate", json={
            "protocol_id": pid, "subject_id": "S1", "visit": "Week 4",
            "readings": [{"field_name": "Systolic Blood Pressure", "value": 1420}]})
        assert r.status_code == 403

        # Seeding needs a locked form, and seeded rows wait for approval.
        assert c.post(f"/api/protocols/{pid}/review", json={"changes": [], "action": "approve_all_remaining"}).status_code == 200
        login(c, APPROVER)
        assert c.post(f"/api/data/seed/{pid}").status_code == 409
        assert c.post(f"/api/protocols/{pid}/lock").status_code == 200
        assert c.post(f"/api/data/seed/{pid}").json()["seeded"] > 0
        assert c.get(f"/api/dashboard/{pid}").json()["data"]["readings"] == 0
        rows = [r["id"] for r in c.get(f"/api/protocols/{pid}/data").json()]
        c.post(f"/api/protocols/{pid}/data/approve", json={"observation_ids": rows})
        add_endpoint(c, pid)
        dash = c.get(f"/api/dashboard/{pid}").json()
        assert dash["stats"] and all(s["pass"] for s in dash["stats"]), "app and independent results must agree"

        r = c.post(f"/api/dashboard/{pid}/unsupported?name=breakdown_by_age")
        assert r.status_code == 403 and "not an approved calculation" in r.json()["detail"]
