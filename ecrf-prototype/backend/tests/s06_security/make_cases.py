"""Writes the access tables in cases/.

    python tests/s06_security/make_cases.py

routes.jsonl        every API route and the permissions that open it
route_matrix.jsonl  every route for every demo account: allowed, forbidden
                    or unauthenticated

The permissions each role holds are read from the table in
docs/roles-and-permissions.md, the document the client approved, not from
the code. The permissions each route asks for are read from the running
application. So the matrix says what the documentation promises for the
routes that exist, and the tests then check that the API keeps the promise.
A new route, or a route whose permission changes, shows up as a difference
in these files and has to be reviewed.
"""

import json
import os
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).parent
BACKEND = HERE.parents[1]
# The document sits beside the prototype on one branch and at the repository root on the other.
DOC = next((p for p in (BACKEND.parent / "docs" / "roles-and-permissions.md",
                        BACKEND.parents[1] / "docs" / "roles-and-permissions.md") if p.exists()),
           BACKEND.parent / "docs" / "roles-and-permissions.md")
CASES = HERE / "cases"

COLUMNS = ["admin", "builder", "data_manager", "monitor", "read_only", "investigator", "site_coordinator",
           "site_data_entry"]
ACCOUNTS = {  # account key -> role
    "admin": "admin", "builder": "builder", "data_manager": "data_manager", "monitor": "monitor",
    "read_only": "read_only", "investigator": "investigator", "site_coordinator": "site_coordinator",
    "site_data_entry": "site_data_entry", "other_site_coordinator": "site_coordinator",
    "other_investigator": "investigator",
}


def documented_permissions() -> dict[str, set[str]]:
    """role -> permissions, from the Markdown table."""
    held: dict[str, set[str]] = {role: set() for role in COLUMNS}
    for line in DOC.read_text(encoding="utf-8").splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) != 10 or not cells[0].startswith("`"):
            continue
        perm = cells[0].strip("`")
        for role, mark in zip(COLUMNS, cells[2:], strict=True):
            if mark == "yes":
                held[role].add(perm)
    return held


def _app():
    if "ecrf" not in sys.modules and "DATABASE_URL" not in os.environ:
        tmp = tempfile.mkdtemp(prefix="ecrf-routes-")
        os.environ["DATABASE_URL"] = f"sqlite:///{tmp}/routes.db"
        os.environ["ECRF_UPLOAD_DIR"] = tmp
    sys.path.insert(0, str(BACKEND))
    from ecrf.api.app import app
    return app


def _permissions_of(route) -> tuple[str, list[str]]:
    """("open" | "signed_in" | "permission", [permissions])."""
    kinds = []
    for dep in route.dependant.dependencies:
        fn = dep.call
        name = getattr(fn, "__qualname__", "")
        if name.startswith("require.<locals>"):
            perms = next(c.cell_contents for c in fn.__closure__ if isinstance(c.cell_contents, tuple))
            return "permission", sorted(perms)
        if name == "current_user":
            kinds.append("signed_in")
    return ("signed_in", []) if kinds else ("open", [])


def _api_routes():
    """Every route object, whichever way this FastAPI version stores an
    included router: flattened into app.routes, or kept as the router."""
    app = _app()
    from ecrf.api import app as app_module
    seen = []
    routers = getattr(app_module, "ROUTERS", ())
    for route in [*app.routes, *(r for router in routers for r in router.routes)]:
        if hasattr(route, "dependant") and getattr(route, "path", "").startswith("/api/"):
            seen.append(route)
    return seen


def routes() -> list[dict]:
    rows = {}
    for route in _api_routes():
        guard, perms = _permissions_of(route)
        for method in sorted(route.methods - {"HEAD", "OPTIONS"}):
            rows[(route.path, method)] = {"method": method, "path": route.path, "guard": guard, "permissions": perms}
    return [rows[k] for k in sorted(rows)]


def route_matrix() -> list[dict]:
    held = documented_permissions()
    _app()
    from ecrf.auth import demo
    seeded_roles = {(u[2], u[3]) for u in demo.USERS}
    if ("MRC", "investigator") not in seeded_roles:
        ACCOUNTS.pop("other_investigator", None)      # this branch has no investigator at the second site
    rows = []
    for r in routes():
        for account in ["anonymous", *ACCOUNTS]:
            if r["guard"] == "open":
                expected = "allowed"
            elif account == "anonymous":
                expected = "unauthenticated"
            elif r["guard"] == "signed_in":
                expected = "allowed"
            else:
                expected = "allowed" if held[ACCOUNTS[account]] & set(r["permissions"]) else "forbidden"
            rows.append({"method": r["method"], "path": r["path"], "account": account, "expected": expected})
    return rows


TABLES = {"routes.jsonl": routes, "route_matrix.jsonl": route_matrix}


def main() -> None:
    CASES.mkdir(exist_ok=True)
    for name, make in TABLES.items():
        rows = make()
        with open(CASES / name, "w", encoding="utf-8", newline="\n") as f:
            for row in rows:
                f.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
        print(f"{name}: {len(rows)} rows")


if __name__ == "__main__":
    main()
