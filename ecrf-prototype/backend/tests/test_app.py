"""App-level behaviour that the deployment relies on."""

from conftest import BUILDER, login
from fastapi.testclient import TestClient

from ecrf.api.app import app


def test_health_reports_database():
    with TestClient(app) as c:
        r = c.get("/api/health")
    assert r.status_code == 200
    assert r.json()["database_ok"] is True


def test_upload_rejects_non_pdf(demo_accounts):
    with TestClient(app) as c:
        login(c, BUILDER)
        r = c.post("/api/protocols/upload", files={"file": ("notes.txt", b"hello", "text/plain")})
    assert r.status_code == 400
