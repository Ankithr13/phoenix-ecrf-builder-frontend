"""Signing in and out, in any order, against a model of who is signed in."""

import pytest
from ecrf_testkit import accounts, clients, worlds
from hypothesis import settings
from hypothesis import strategies as st
from hypothesis.stateful import RuleBasedStateMachine, invariant, precondition, rule

pytestmark = [pytest.mark.api, pytest.mark.property, pytest.mark.stateful, pytest.mark.security]

LIMIT = accounts.max_login_failures() or 10**9
KEYS = st.sampled_from(["admin", "data_manager", "monitor", "site_coordinator", "other_site_coordinator"])
BROWSERS = st.sampled_from(["laptop", "tablet"])


class SessionMachine(RuleBasedStateMachine):
    """Two browsers. Each is signed in as at most one person."""

    def __init__(self):
        super().__init__()
        self.world = worlds.open_world("empty")
        self.browser = {"laptop": clients.anonymous(), "tablet": clients.anonymous()}
        self.who = {"laptop": None, "tablet": None}
        self.failures: dict[str, int] = {}

    def teardown(self):
        for c in self.browser.values():
            c.close()
        worlds.close_world(self.world)

    @rule(browser=BROWSERS, key=KEYS)
    def sign_in(self, browser, key):
        email = accounts.email(key)
        r = self.browser[browser].post("/api/auth/login", json={"email": email, "password": accounts.PASSWORD})
        if self.failures.get(email, 0) >= LIMIT:
            assert r.status_code == 429
            return
        assert r.status_code == 200 and r.json()["user"]["email"] == email
        self.who[browser] = key
        self.failures[email] = 0

    @rule(browser=BROWSERS, key=KEYS, password=st.sampled_from(["wrong", "", "demo12345", "DEMO1234"]))
    def sign_in_with_a_wrong_password(self, browser, key, password):
        email = accounts.email(key)
        r = self.browser[browser].post("/api/auth/login", json={"email": email, "password": password})
        if self.failures.get(email, 0) >= LIMIT:
            assert r.status_code == 429
        else:
            assert r.status_code == 401
            self.failures[email] = self.failures.get(email, 0) + 1

    @rule(browser=BROWSERS)
    def sign_out(self, browser):
        assert self.browser[browser].post("/api/auth/logout").status_code == 200
        self.who[browser] = None

    @precondition(lambda self: any(self.who.values()))
    @rule(browser=BROWSERS)
    def sign_out_twice_is_harmless(self, browser):
        self.browser[browser].post("/api/auth/logout")
        assert self.browser[browser].post("/api/auth/logout").status_code == 200
        self.who[browser] = None

    @invariant()
    def each_browser_is_who_the_model_says(self):
        for name, c in self.browser.items():
            r = c.get("/api/auth/me")
            key = self.who[name]
            if key is None:
                assert r.status_code == 401
            else:
                body = r.json()
                assert r.status_code == 200 and body["user"]["email"] == accounts.email(key)
                assert body["role"] == accounts.role_of(key)

    @invariant()
    def a_failed_attempt_never_signs_anyone_out(self):
        # Covered by the invariant above: `who` only changes on success or sign-out.
        assert set(self.who) == {"laptop", "tablet"}


SessionMachine.TestCase.settings = settings(max_examples=12, stateful_step_count=14, deadline=None, derandomize=True)


@pytest.mark.usefixtures("schema")
class TestSessions(SessionMachine.TestCase):
    pass
