"""Every route, called as every demo account.

The expected answer for each pair is in cases/route_matrix.jsonl, built from
the permission table in docs/roles-and-permissions.md. This test makes the
call and checks that the API gives that answer: 401 without a session, 403
without the permission, and anything else (success, or a refusal about the
request itself) with it.

Calls that the role may make are aimed at a study that does not exist, or
carry an empty body, so that being allowed never changes the shared study.
"""

import re

import pytest
from ecrf_testkit import accounts, cases, dbtools

pytestmark = [pytest.mark.api, pytest.mark.security]

MATRIX = cases.load(__file__, "route_matrix.jsonl")
ROUTES = cases.load(__file__, "routes.jsonl")
NOWHERE = 999_999

# Handled by their own tests: signing in and out change the session being
# used, and loading the sample creates a study.
SPECIAL = {("POST", "/api/auth/login"), ("POST", "/api/auth/logout"), ("POST", "/api/auth/change-password"),
           ("POST", "/api/protocols/sample")}
ROWS = [r for r in MATRIX if (r["method"], r["path"]) not in SPECIAL]

# Routes narrower than their permission. protocol.view is held by every role,
# and these then let in only one side: the sponsor's working views of a
# form, and the site portal's own list of studies. (scope.require_sponsor_side
# and scope.require_site_side.) The permission table cannot express this, so
# it is written down here and checked both ways.
ONE_SIDE_ONLY = {
    ("GET", "/api/protocols/{protocol_id}/approver"): "sponsor",
    ("GET", "/api/protocols/{protocol_id}/checks"): "sponsor",
    ("GET", "/api/protocols/{protocol_id}/comments"): "sponsor",
    ("GET", "/api/protocols/{protocol_id}/form-history"): "sponsor",
    ("GET", "/api/protocols/{protocol_id}/sites"): "sponsor",
    ("GET", "/api/studies"): "site",
}


def wrong_side(row) -> bool:
    side = ONE_SIDE_ONLY.get((row["method"], row["path"]))
    return side is not None and row["account"] != "anonymous" and accounts.BY_KEY[row["account"]].org_type != side


def url_for(row, pid) -> str:
    """Fill the path. A read by an allowed account looks at the real study;
    everything else is pointed at a study that is not there."""
    safe = row["method"] == "GET" and row["expected"] == "allowed"
    def fill(match):
        name = match.group(1)
        if name == "protocol_id":
            return str(pid if safe else NOWHERE)
        return "missing" if name in ("form", "field_id", "number") else str(NOWHERE)
    return re.sub(r"\{(\w+)\}", fill, row["path"])


def call(client, row, pid):
    kwargs = {} if row["method"] in ("GET", "DELETE") else {"json": {}}
    return client.request(row["method"], url_for(row, pid), **kwargs)


@pytest.mark.parametrize("row", ROWS, ids=[f"{r['account']}-{r['method']}-{r['path']}" for r in ROWS])
def test_route_as_account(seeded_world, row):
    r = call(seeded_world.as_(row["account"]), row, seeded_world.pid)
    if row["expected"] == "unauthenticated":
        assert r.status_code == 401, r.text
        assert r.json() == {"detail": "Sign in to continue"}
    elif row["expected"] == "forbidden" or wrong_side(row):
        assert r.status_code == 403, r.text
        role = accounts.role_of(row["account"])
        assert r.json() == {"detail": f"Your role ({role}) cannot do this"}
    else:
        assert r.status_code not in (401, 403, 500), f"{r.status_code} {r.text[:300]}"


def test_refused_calls_wrote_nothing(seeded_world):
    """Runs after the matrix in this module: the study is as it was seeded."""
    assert dbtools.status_counts(seeded_world.pid) == {"submitted": 731}
    counts = dbtools.table_counts()
    assert (counts["protocol"], counts["subject"], counts["query"], counts["signoff"], counts["sap_item"]) == (1, 20, 0, 0, 0)
    assert counts["user"] == len(accounts.ACCOUNTS) and counts["edit_check"] == 126


class TestTheTablesThemselves:
    def test_tables_are_current(self):
        cases.assert_current(__file__, cases.generator(__file__).TABLES)

    def test_every_route_and_account_is_in_the_matrix(self):
        pairs = {(r["method"], r["path"], r["account"]) for r in MATRIX}
        assert len(pairs) == len(MATRIX) == len(ROUTES) * (len(accounts.ALL_KEYS) + 1)

    def test_one_sided_routes_exist_and_would_otherwise_be_open_to_all(self):
        known = {(r["method"], r["path"]): r for r in ROUTES}
        for key in ONE_SIDE_ONLY:
            assert key in known and known[key]["permissions"] == ["protocol.view"], key

    def test_only_these_routes_need_no_permission(self):
        unguarded = sorted((r["method"], r["path"], r["guard"]) for r in ROUTES if r["guard"] != "permission")
        assert unguarded == [
            ("GET", "/api/auth/me", "signed_in"), ("GET", "/api/health", "open"),
            ("POST", "/api/auth/change-password", "signed_in"), ("POST", "/api/auth/login", "open"),
            ("POST", "/api/auth/logout", "open"),
        ]

    def test_every_named_permission_is_documented(self):
        documented = set().union(*cases.generator(__file__).documented_permissions().values())
        used = {p for r in ROUTES for p in r["permissions"]}
        assert used <= documented, f"routes ask for undocumented permissions: {sorted(used - documented)}"

    def test_the_documented_table_matches_the_code(self):
        from ecrf.auth import permissions
        documented = cases.generator(__file__).documented_permissions()
        assert {role: set(perms) for role, perms in permissions.PERMISSIONS.items()} == documented

    def test_every_route_is_refused_to_somebody(self):
        """No guarded route is open to all eight roles except the ones that only need protocol.view."""
        for r in ROUTES:
            if r["guard"] != "permission" or r["permissions"] == ["protocol.view"]:
                continue
            refused = [m for m in MATRIX if (m["method"], m["path"]) == (r["method"], r["path"]) and m["expected"] == "forbidden"]
            assert refused, f"{r['method']} {r['path']} is open to every role"

    @pytest.mark.parametrize("method", ["POST", "PUT", "PATCH", "DELETE"])
    def test_no_writing_route_is_open(self, method):
        open_writes = [r["path"] for r in ROUTES if r["method"] == method and r["guard"] == "open"
                       and r["path"] not in ("/api/auth/login", "/api/auth/logout")]
        assert open_writes == []

    def test_read_only_role_can_call_no_writing_route_that_changes_study_data(self):
        allowed = [(m["method"], m["path"]) for m in MATRIX if m["account"] == "read_only" and m["expected"] == "allowed"
                   and m["method"] != "GET"]
        assert sorted(allowed) == [("POST", "/api/auth/change-password"), ("POST", "/api/auth/login"),
                                   ("POST", "/api/auth/logout"), ("POST", "/api/notifications/read-all"),
                                   ("POST", "/api/notifications/{notification_id}/read")]

    def test_admin_cannot_reach_clinical_data(self):
        for m in MATRIX:
            if m["account"] == "admin" and re.search(r"/data|/listing|/signoff$|/monitor-review", m["path"]) and "seed" not in m["path"]:
                assert m["expected"] == "forbidden", m
