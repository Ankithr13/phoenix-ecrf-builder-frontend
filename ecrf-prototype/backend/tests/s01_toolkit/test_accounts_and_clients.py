"""The toolkit's list of demo accounts must match the application's."""

import pytest
from ecrf_testkit import accounts, clients, dbtools

from ecrf.auth import demo, permissions

pytestmark = pytest.mark.api


def test_every_demo_user_is_listed_once():
    assert sorted(a.email for a in accounts.ACCOUNTS) == sorted(u[0] for u in demo.USERS)
    assert len({a.key for a in accounts.ACCOUNTS}) == len(accounts.ACCOUNTS)


def test_roles_match_the_permission_matrix():
    assert set(accounts.ALL_ROLES) == set(permissions.SPONSOR_ROLES) | set(permissions.SITE_ROLES)
    assert set(accounts.SPONSOR_ROLES) == set(permissions.SPONSOR_ROLES)
    assert set(accounts.SITE_ROLES) == set(permissions.SITE_ROLES)


@pytest.mark.parametrize("key", accounts.ALL_KEYS)
def test_lookup_helpers_agree(key):
    a = accounts.BY_KEY[key]
    assert accounts.email(key) == a.email
    assert accounts.role_of(key) == a.role
    assert accounts.BY_EMAIL[a.email] is a
    assert key in accounts.keys_with_role(a.role)
    assert (key in accounts.sponsor_keys()) == (a.org_type == "sponsor")
    assert (key in accounts.site_keys()) == (a.org_type == "site")


@pytest.mark.parametrize("key", accounts.ALL_KEYS)
def test_each_account_signs_in_with_its_role(empty_world, key):
    me = clients.ok(empty_world.as_(key).get("/api/auth/me"), "me")
    a = accounts.BY_KEY[key]
    assert me["user"]["email"] == a.email
    assert me["role"] == a.role
    assert me["org"]["code"] == a.org_code


def test_clients_are_reused_and_fresh_ones_are_separate(empty_world):
    c = empty_world.clients
    assert c["admin"] is c["admin"]
    other = c.fresh("admin")
    try:
        assert other is not c["admin"]
        assert other.get("/api/auth/me").status_code == 200
    finally:
        other.close()


def test_anonymous_client_is_refused(empty_world):
    assert empty_world.as_("anonymous").get("/api/auth/me").status_code == 401


def test_ok_reports_the_response_on_failure(empty_world):
    r = empty_world.as_("anonymous").get("/api/auth/me")
    with pytest.raises(AssertionError) as e:
        clients.ok(r, "read my account")
    assert "read my account" in str(e.value) and "401" in str(e.value)


@pytest.mark.parametrize("code,klass", [(200, "ok"), (201, "ok"), (204, "ok"), (301, "other_301"), (400, "refused"), (405, "method_not_allowed"),
                                        (401, "unauthenticated"), (403, "forbidden"), (404, "not_found"),
                                        (409, "refused"), (422, "refused"), (429, "other_429"), (500, "server_error")])
def test_status_class(code, klass):
    assert clients.status_class(code) == klass


def test_monitor_site_assignment_matches_the_seed(empty_world):
    ids = dbtools.org_ids()
    assert set(accounts.SITE_CODES) <= set(ids)
    assert accounts.MONITOR_SITES == ("BGH",)
    assert dbtools.table_counts()["monitor_site"] == 1
