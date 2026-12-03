"""The wrong-password limit, and the setting that turns it off."""

from dataclasses import replace

from conftest import APPROVER, PASSWORD

from ecrf.auth import sessions


def test_the_wrong_password_limit_can_be_turned_off(client, demo_accounts, monkeypatch):
    """LOGIN_MAX_FAILURES=0 lets a demo audience mistype a shared password freely."""
    for _ in range(6):
        client.post("/api/auth/login", json={"email": APPROVER, "password": "wrong"})
    assert client.post("/api/auth/login", json={"email": APPROVER, "password": PASSWORD}).status_code != 200

    monkeypatch.setattr(sessions, "config", replace(sessions.config, login_max_failures=0))
    assert client.post("/api/auth/login", json={"email": APPROVER, "password": PASSWORD}).status_code == 200
