"""Sessions: the cookie, the lockout, sign-out, expiry and account state."""

from datetime import timedelta

import pytest
from ecrf_testkit import accounts, clients, dbtools
from ecrf_testkit.clients import ok
from sqlalchemy import select, update

from ecrf.auth import sessions
from ecrf.storage import db
from ecrf.storage.models import User, UserSession, utcnow

pytestmark = [pytest.mark.api, pytest.mark.security]

ADMIN = accounts.email("admin")
CRC = accounts.email("site_coordinator")


def login(c, email=ADMIN, password=accounts.PASSWORD):
    return c.post("/api/auth/login", json={"email": email, "password": password})


@pytest.fixture
def browser(fresh_empty):
    c = clients.anonymous()
    yield c
    c.close()


def cookie_header(r) -> str:
    return r.headers.get("set-cookie", "")


class TestCookie:
    def test_signing_in_sets_an_http_only_lax_cookie(self, browser):
        r = login(browser)
        header = cookie_header(r).lower()
        assert sessions.COOKIE in header and "httponly" in header and "samesite=lax" in header and "path=/" in header
        assert "max-age=" in header

    def test_the_token_is_long_and_never_echoed_in_the_body(self, browser):
        r = login(browser)
        token = r.cookies.get(sessions.COOKIE) or browser.cookies.get(sessions.COOKIE)
        assert len(token) >= 40
        assert token not in r.text

    def test_only_a_hash_of_the_token_is_stored(self, browser):
        login(browser)
        token = browser.cookies.get(sessions.COOKIE)
        with db.session() as s:
            stored = list(s.scalars(select(UserSession.token_hash)))
        assert len(stored) == 1 and stored[0] != token and len(stored[0]) == 64
        assert stored[0] == sessions._hash(token)

    def test_two_sign_ins_get_different_tokens(self, fresh_empty):
        a, b = clients.anonymous(), clients.anonymous()
        try:
            login(a), login(b)
            assert a.cookies.get(sessions.COOKIE) != b.cookies.get(sessions.COOKIE)
        finally:
            a.close(), b.close()

    @pytest.mark.parametrize("forged", ["", "x", "A" * 43, "../../etc/passwd", "null", "' OR 1=1 --"])
    def test_a_made_up_token_is_nobody(self, browser, forged):
        browser.cookies.set(sessions.COOKIE, forged)
        assert browser.get("/api/auth/me").status_code == 401

    def test_changing_one_character_of_a_real_token_is_nobody(self, browser):
        login(browser)
        token = browser.cookies.get(sessions.COOKIE)
        flipped = token[:-1] + ("A" if token[-1] != "A" else "B")
        browser.cookies.clear()
        browser.cookies.set(sessions.COOKIE, flipped)
        assert browser.get("/api/auth/me").status_code == 401

    def test_no_password_or_hash_in_any_auth_response(self, browser):
        r = login(browser)
        me = browser.get("/api/auth/me")
        for body in (r.text, me.text):
            assert "password_hash" not in body and "scrypt" not in body and accounts.PASSWORD not in body


class TestSignOut:
    def test_sign_out_ends_the_session_on_the_server(self, browser):
        login(browser)
        token = browser.cookies.get(sessions.COOKIE)
        assert browser.post("/api/auth/logout").status_code == 200
        browser.cookies.set(sessions.COOKIE, token)     # a copied cookie is no use afterwards
        assert browser.get("/api/auth/me").status_code == 401

    def test_sign_out_without_a_session_is_harmless(self, browser):
        assert browser.post("/api/auth/logout").json() == {"ok": True}

    def test_signing_out_one_browser_leaves_the_other(self, fresh_empty):
        a, b = clients.anonymous(), clients.anonymous()
        try:
            login(a), login(b)
            a.post("/api/auth/logout")
            assert a.get("/api/auth/me").status_code == 401 and b.get("/api/auth/me").status_code == 200
        finally:
            a.close(), b.close()


class TestExpiry:
    def test_an_expired_session_is_refused(self, browser):
        login(browser)
        with db.session() as s:
            s.execute(update(UserSession).values(expires_at=utcnow() - timedelta(seconds=1)))
            s.commit()
        assert browser.get("/api/auth/me").status_code == 401

    def test_a_session_about_to_expire_still_works(self, browser):
        login(browser)
        with db.session() as s:
            s.execute(update(UserSession).values(expires_at=utcnow() + timedelta(seconds=30)))
            s.commit()
        assert browser.get("/api/auth/me").status_code == 200

    def test_sign_in_records_the_time(self, browser):
        login(browser)
        with db.session() as s:
            assert s.scalars(select(User.last_login_at).where(User.email == ADMIN)).one() is not None


class TestLockout:
    def test_five_wrong_passwords_lock_that_email(self, browser):
        for _ in range(5):
            assert login(browser, password="wrong").status_code == 401
        r = login(browser, password="wrong")
        assert r.status_code == 429 and "Too many attempts" in r.text

    def test_the_right_password_is_refused_too_while_locked(self, browser):
        for _ in range(5):
            login(browser, password="wrong")
        assert login(browser).status_code == 429

    def test_other_accounts_are_not_affected(self, browser):
        for _ in range(6):
            login(browser, password="wrong")
        assert login(browser, email=CRC).status_code == 200

    def test_four_wrong_then_right_clears_the_count(self, browser):
        for _ in range(4):
            login(browser, password="wrong")
        assert login(browser).status_code == 200
        for _ in range(4):
            assert login(browser, password="wrong").status_code == 401
        assert login(browser).status_code == 200

    def test_the_email_is_matched_without_case_or_padding(self, browser):
        for variant in (ADMIN.upper(), f"  {ADMIN}  ", ADMIN.title()):
            login(browser, email=variant, password="wrong")
        login(browser, password="wrong"), login(browser, password="wrong")
        assert login(browser).status_code == 429

    def test_unknown_emails_are_counted_as_well(self, browser):
        for _ in range(5):
            assert login(browser, email="nobody@nowhere.demo", password="x").status_code == 401
        assert login(browser, email="nobody@nowhere.demo", password="x").status_code == 429

    def test_an_existing_session_survives_a_lockout(self, browser):
        login(browser)
        other = clients.anonymous()
        try:
            for _ in range(6):
                login(other, password="wrong")
        finally:
            other.close()
        assert browser.get("/api/auth/me").status_code == 200


class TestOneMessage:
    @pytest.mark.parametrize("email,password", [(ADMIN, "wrong"), ("nobody@nowhere.demo", accounts.PASSWORD),
                                                ("", ""), (ADMIN, ""), ("not-an-email", "x")])
    def test_every_failure_reads_the_same(self, browser, email, password):
        r = login(browser, email, password)
        known = login(browser, ADMIN, "definitely wrong")
        assert r.status_code == 401 and r.json() == known.json()

    @pytest.mark.parametrize("body", [{}, {"email": ADMIN}, {"password": "x"}, {"email": 5, "password": 5}, []])
    def test_a_malformed_body_is_a_validation_error_not_a_crash(self, browser, body):
        assert browser.post("/api/auth/login", json=body).status_code == 422


class TestAccountState:
    def _admin(self, w):
        return w.as_("admin")

    def test_a_deactivated_user_cannot_sign_in_and_loses_the_open_session(self, fresh_empty):
        w = fresh_empty
        victim = clients.signed_in(CRC, accounts.PASSWORD)
        try:
            uid = dbtools.user_id(CRC)
            ok(self._admin(w).post(f"/api/admin/users/{uid}/deactivate"), "deactivate")
            assert victim.get("/api/auth/me").status_code == 401
            assert login(clients.anonymous(), email=CRC).status_code == 401
            ok(self._admin(w).post(f"/api/admin/users/{uid}/reactivate"), "reactivate")
            assert login(victim, email=CRC).status_code == 200
        finally:
            victim.close()

    def test_an_admin_cannot_deactivate_themselves(self, fresh_empty):
        r = self._admin(fresh_empty).post(f"/api/admin/users/{dbtools.user_id(ADMIN)}/deactivate")
        assert r.status_code == 409

    def test_a_reset_password_opens_only_the_change_password_screen(self, fresh_empty):
        w = fresh_empty
        uid = dbtools.user_id(CRC)
        temp = ok(self._admin(w).post(f"/api/admin/users/{uid}/reset-password"), "reset")
        temporary = next(v for k, v in temp.items() if "password" in k and isinstance(v, str))
        c = clients.anonymous()
        try:
            assert login(c, email=CRC).status_code == 401, "the old password no longer works"
            me = login(c, email=CRC, password=temporary).json()
            assert me["must_change_password"] is True
            blocked = c.get("/api/studies")
            assert blocked.status_code == 403 and blocked.json()["detail"]["code"] == "must_change_password"
            assert c.get("/api/auth/me").status_code == 200
            changed = c.post("/api/auth/change-password", json={"current_password": temporary, "new_password": "a-new-pass-9"})
            assert changed.status_code == 200 and changed.json()["must_change_password"] is False
            assert c.get("/api/studies").status_code == 200
        finally:
            c.close()

    @pytest.mark.parametrize("new,status", [("short", 422), ("1234567", 422), (accounts.PASSWORD, 422), ("12345678", 200)])
    def test_change_password_rules(self, fresh_empty, new, status):
        c = clients.signed_in(CRC, accounts.PASSWORD)
        try:
            r = c.post("/api/auth/change-password", json={"current_password": accounts.PASSWORD, "new_password": new})
            assert r.status_code == status
        finally:
            c.close()

    def test_change_password_needs_the_current_one(self, fresh_empty):
        c = clients.signed_in(CRC, accounts.PASSWORD)
        try:
            r = c.post("/api/auth/change-password", json={"current_password": "wrong", "new_password": "another-pass-1"})
            assert r.status_code == 403
            assert login(clients.anonymous(), email=CRC).status_code == 200
        finally:
            c.close()

    def test_changing_a_password_is_recorded(self, fresh_empty):
        c = clients.signed_in(CRC, accounts.PASSWORD)
        try:
            c.post("/api/auth/change-password", json={"current_password": accounts.PASSWORD, "new_password": "another-pass-1"})
        finally:
            c.close()
        assert [e.action for e in dbtools.access_events(CRC)][-1] == "password_changed"
