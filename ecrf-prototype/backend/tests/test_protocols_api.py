"""Protocols API: load the sample, extract, review into a new version."""

import os

os.environ["ECRF_BACKEND"] = "mock"

from conftest import BUILDER, login
from fastapi.testclient import TestClient

from ecrf.api.app import app


def test_extract_and_review_creates_new_version(demo_accounts):
    with TestClient(app) as c:
        login(c, BUILDER)
        pid = c.post("/api/protocols/sample").json()["id"]
        if c.get(f"/api/protocols/{pid}/draft").json()["draft"] is None:
            c.post(f"/api/protocols/{pid}/extract")
        before = c.get(f"/api/protocols/{pid}/draft").json()["version"]
        r = c.post(f"/api/protocols/{pid}/review", json={
            "changes": [{"visit": "Week 4", "name": "Systolic Blood Pressure",
                         "status": "approved", "max": 220}]})
        assert r.json()["version"] == before + 1
        sec = c.get(f"/api/protocols/{pid}/section/7.3.2").json()
        assert "triplicate" in sec["text"]
