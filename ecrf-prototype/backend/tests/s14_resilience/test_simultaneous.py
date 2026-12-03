"""Several people at once: reads and sign-ins in parallel."""

from concurrent.futures import ThreadPoolExecutor

import pytest
from ecrf_testkit import accounts, clients

pytestmark = [pytest.mark.api, pytest.mark.concurrency]

READS = ["/api/protocols/{pid}/data", "/api/dashboard/{pid}", "/api/dashboard/{pid}/page-status", "/api/queries",
         "/api/protocols/{pid}/draft", "/api/protocols/{pid}/checks", "/api/notifications/unread-count"]


def test_parallel_reads_all_succeed_and_agree(seeded_world):
    w = seeded_world
    dm = w.as_("data_manager")
    urls = [u.replace("{pid}", str(w.pid)) for u in READS] * 6
    with ThreadPoolExecutor(max_workers=8) as pool:
        responses = list(pool.map(dm.get, urls))
    assert [r.status_code for r in responses] == [200] * len(urls)
    by_url: dict[str, set] = {}
    for url, r in zip(urls, responses, strict=True):
        by_url.setdefault(url, set()).add(r.text if "dashboard" not in url or "page-status" in url else len(r.text) > 0)
    assert all(len(v) == 1 for v in by_url.values()), "the same read gave different answers"


def test_each_site_sees_only_its_own_data_under_parallel_load(seeded_world):
    w = seeded_world

    def fetch(who):
        return who, w.as_(who).get(f"/api/protocols/{w.pid}/data").json()
    jobs = ["site_coordinator", "other_site_coordinator", "monitor", "data_manager"] * 8
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(fetch, jobs))
    wanted = {"site_coordinator": {"BGH"}, "other_site_coordinator": {"MRC"}, "monitor": {"BGH"},
              "data_manager": {"BGH", "MRC"}}
    for who, rows in results:
        assert {r["site"] for r in rows} == wanted[who], f"{who} saw another scope's rows"


def test_many_sign_ins_at_once_each_get_their_own_session(seeded_world):
    def sign_in(key):
        c = clients.signed_in(accounts.email(key), accounts.PASSWORD)
        try:
            return key, c.get("/api/auth/me").json()["user"]["email"]
        finally:
            c.close()
    keys = ["admin", "data_manager", "monitor", "site_coordinator", "investigator", "read_only"] * 3
    with ThreadPoolExecutor(max_workers=6) as pool:
        results = list(pool.map(sign_in, keys))
    assert all(email == accounts.email(key) for key, email in results)
