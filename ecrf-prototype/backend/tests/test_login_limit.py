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


def test_looking_up_an_email_does_not_store_it(monkeypatch):
    """Checking the limit for an email that never failed adds no entry."""
    for i in range(50):
        assert not sessions.too_many_failures(f"nobody{i}@example.com")
    assert sessions._failures == {}


def test_expired_failures_are_forgotten(monkeypatch):
    now = [1000.0]
    monkeypatch.setattr(sessions.time, "monotonic", lambda: now[0])
    sessions.record_failure("a@example.com")
    now[0] += sessions._WINDOW_SECONDS + 1
    assert not sessions.too_many_failures("a@example.com")
    assert "a@example.com" not in sessions._failures


def test_the_failure_table_has_a_size_cap(monkeypatch):
    """Random emails cannot grow the table without limit. Expired entries go
    first; past the cap, the oldest live ones do."""
    monkeypatch.setattr(sessions, "_MAX_TRACKED", 20)
    now = [1000.0]
    monkeypatch.setattr(sessions.time, "monotonic", lambda: now[0])
    for i in range(10):
        sessions.record_failure(f"old{i}@example.com")
    now[0] += sessions._WINDOW_SECONDS + 1
    for i in range(100):
        now[0] += 1
        sessions.record_failure(f"new{i}@example.com")
        assert len(sessions._failures) <= 20
    assert not any(e.startswith("old") for e in sessions._failures), "expired entries pruned"
    assert "new99@example.com" in sessions._failures and "new0@example.com" not in sessions._failures


def test_a_spray_of_addresses_cannot_reset_a_lockout(monkeypatch):
    """Four wrong guesses at one account, then a flood of made-up addresses
    to overflow the table, then the fifth guess: still locked out."""
    monkeypatch.setattr(sessions, "_MAX_TRACKED", 20)
    for _ in range(4):
        sessions.record_failure("target@example.com")
    for i in range(500):
        sessions.record_failure(f"spray{i}@example.com")
    sessions.record_failure("target@example.com")
    assert sessions.too_many_failures("target@example.com")
