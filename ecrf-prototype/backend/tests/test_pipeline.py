"""End to end against the mock backend. No network, no key, no GPU.
conftest.py sets the backend and a temporary database before this imports."""

from fastapi.testclient import TestClient

from ecrf.api.app import app


def test_full_flow():
    c = TestClient(app)
    with c:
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

        r = c.post("/api/data/validate", json={
            "protocol_id": pid, "subject_id": "S1", "visit": "Week 4",
            "readings": [{"field_name": "Systolic Blood Pressure", "value": 1420}]})
        assert not r.json()["ok"]

        c.post(f"/api/data/seed/{pid}")
        dash = c.get(f"/api/dashboard/{pid}").json()
        assert all(s["pass"] for s in dash["stats"]), "app and independent results must agree"

        r = c.post(f"/api/dashboard/{pid}/unsupported?name=breakdown_by_age")
        assert r.status_code == 403
