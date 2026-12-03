"""Behaviour that depends on the date or the clock."""

import time
from datetime import date, datetime, timedelta

import pytest
from ecrf_testkit import accounts, branch, builders, clients

from ecrf.api import data
from ecrf.auth import sessions

pytestmark = [pytest.mark.api, pytest.mark.resilience]

ADMIN = accounts.email("admin")
LIMIT = accounts.max_login_failures()


def wrong(c):
    return c.post("/api/auth/login", json={"email": ADMIN, "password": "wrong"})


def right(c):
    return c.post("/api/auth/login", json={"email": ADMIN, "password": accounts.PASSWORD})


@pytest.fixture
def browser(fresh_empty):
    c = clients.anonymous()
    yield c
    c.close()


@pytest.mark.skipif(LIMIT <= 0, reason="the sign-in limit is switched off in this configuration")
class TestLockoutWindow:
    def test_the_lockout_ends_fifteen_minutes_after_the_failures(self, browser, monkeypatch):
        start = time.monotonic()
        monkeypatch.setattr(sessions.time, "monotonic", lambda: start)
        for _ in range(LIMIT):
            wrong(browser)
        assert right(browser).status_code == 429
        monkeypatch.setattr(sessions.time, "monotonic", lambda: start + 14 * 60 + 59)
        assert right(browser).status_code == 429
        monkeypatch.setattr(sessions.time, "monotonic", lambda: start + 15 * 60 + 1)
        assert right(browser).status_code == 200

    def test_old_failures_do_not_count_towards_a_new_lockout(self, browser, monkeypatch):
        start = time.monotonic()
        monkeypatch.setattr(sessions.time, "monotonic", lambda: start)
        for _ in range(LIMIT - 1):
            wrong(browser)
        monkeypatch.setattr(sessions.time, "monotonic", lambda: start + 16 * 60)
        assert wrong(browser).status_code == 401
        assert right(browser).status_code == 200, "one recent failure, not five"

    def test_the_window_slides(self, browser, monkeypatch):
        start = time.monotonic()
        for i in range(LIMIT):
            monkeypatch.setattr(sessions.time, "monotonic", lambda i=i: start + i * 4 * 60)   # one every four minutes
            assert wrong(browser).status_code == 401
        # Only the failures of the last fifteen minutes are held against the account.
        monkeypatch.setattr(sessions.time, "monotonic", lambda: start + LIMIT * 4 * 60)
        assert right(browser).status_code in (200, 429)
        if LIMIT * 4 > 15 + 4:
            assert right(browser).status_code == 200


class TestDatesInValues:
    FIELD = builders.date()

    @pytest.mark.parametrize("offset,ok_", [(0, True), (1, True), (2, False), (-126, True), (-127, False)])
    def test_the_accepted_years_move_with_the_calendar(self, offset, ok_):
        this_year = date.today().year
        year = this_year + offset if offset >= 0 else max(1900 + (offset + 126), 1899) if offset <= -126 else this_year + offset
        result = data.validate(self.FIELD, f"{year}-06-15")
        assert (result is None) is ok_, f"{year}: {result}"

    @pytest.mark.parametrize("value", ["2024-02-29", "2000-02-29", "1900-01-01"])
    def test_real_calendar_days(self, value):
        assert data.validate(self.FIELD, value) is None

    @pytest.mark.parametrize("value", ["2023-02-29", "1900-02-29", "2026-04-31", "2026-00-01", "2026-01-00"])
    def test_days_that_do_not_exist(self, value):
        assert data.validate(self.FIELD, value) == "must be a date, YYYY-MM-DD"

    def test_with_the_calendar_frozen_at_new_year(self):
        freezegun = pytest.importorskip("freezegun", reason="needs freezegun")
        with freezegun.freeze_time("2030-12-31 23:59:59"):
            assert data.validate(self.FIELD, "2031-01-01") is None
            assert data.validate(self.FIELD, "2032-01-01") == "date is out of range"
        with freezegun.freeze_time("2031-01-01 00:00:01"):
            assert data.validate(self.FIELD, "2032-01-01") is None


@branch.skip_unless(branch.has(__import__("ecrf"), "__version__") and __import__("importlib").util.find_spec("ecrf.clock") is not None,
                    "ecrf.clock")
class TestTheApplicationClock:
    @pytest.fixture(autouse=True)
    def real_time_afterwards(self):
        from ecrf import clock
        yield
        clock.set_to(None)

    def test_it_follows_real_time_until_set(self):
        from ecrf import clock
        before = datetime.utcnow() if hasattr(datetime, "utcnow") else None
        now = clock.now()
        assert now.tzinfo is None
        assert before is None or abs((now - before).total_seconds()) < 5
        assert clock.today() == now.date()

    def test_set_to_fixes_it_and_none_releases_it(self):
        from ecrf import clock
        at = datetime(2026, 3, 1, 9, 30)
        clock.set_to(at)
        assert clock.now() == at and clock.today() == date(2026, 3, 1)
        clock.set_to(None)
        assert clock.now() != at

    def test_an_aware_time_is_refused(self):
        from datetime import UTC

        from ecrf import clock
        with pytest.raises(ValueError, match="naive UTC"):
            clock.set_to(datetime(2026, 3, 1, tzinfo=UTC))

    def test_rows_written_while_the_clock_is_set_carry_that_time(self, fresh_enrolled):
        from ecrf_testkit import dbtools

        from ecrf import clock
        w = fresh_enrolled
        at = datetime(2026, 2, 2, 8, 0)
        clock.set_to(at)
        subject = w.subject_codes("BGH")[0]
        w.enter_one(subject, "Day 1", "Weight", 70.5)
        clock.set_to(None)
        row = dbtools.observations(w.pid, subject=subject, visit="Day 1")[0]
        assert abs(row.entered_at - at) < timedelta(seconds=1)
