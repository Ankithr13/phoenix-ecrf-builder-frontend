"""Studies at each stage of the workflow, built through the real API.

    with worlds.seeded() as w:
        rows = w.rows()                    # as the data manager
        w.as_("monitor").get(...)          # as anyone else

One world at a time. A world owns the whole test database: building one
empties every table first and leaving it empties them again, so the tests
that follow (including the original ones) start clean. Asking for a second
world while one is open is a mistake in the test, and fails loudly.

Stages, each including the one before:

    empty      the nine demo accounts and three organisations
    draft      + the sample protocol loaded and extracted (one field flagged)
    reviewed   + every field approved by the builder
    locked     + form locked by the data manager, both sites assigned
    enrolled   + patients registered at each site, nothing entered
    seeded     + 20 synthetic patients with submitted values (10 per site)
    approved   + every submitted value approved
"""

from contextlib import contextmanager
from dataclasses import dataclass, field

from fastapi.testclient import TestClient

from ecrf.auth import demo
from ecrf.storage import db
from ecrf_testkit import accounts, dbtools, entry, forms
from ecrf_testkit.clients import Clients, ok

_ACTIVE: list["World"] = []


@dataclass
class World:
    stage: str
    clients: Clients = field(default_factory=Clients)
    pid: int | None = None
    sites: dict[str, int] = field(default_factory=dict)   # BGH -> organisation id
    _draft: dict | None = None

    # ------------------------------------------------------------ people
    def as_(self, key: str) -> TestClient:
        return self.clients[key]

    @staticmethod
    def coordinator_of(site: str) -> str:
        return "site_coordinator" if site == "BGH" else "other_site_coordinator"

    @staticmethod
    def site_of(subject: str) -> str:
        return subject.split("-")[0]

    # ------------------------------------------------------------- form
    def draft_response(self) -> dict:
        return ok(self.as_("data_manager").get(f"/api/protocols/{self.pid}/draft"), "read draft")

    def draft(self, refresh: bool = False) -> dict:
        if self._draft is None or refresh:
            self._draft = self.draft_response()["draft"]
        return self._draft

    def field(self, visit: str, name: str) -> dict:
        return forms.field(self.draft(), visit, name)

    def field_id(self, visit: str, name: str) -> str:
        return forms.field_id(self.draft(), visit, name)

    # --------------------------------------------------------- patients
    def register(self, site: str = "BGH", **body) -> str:
        r = self.as_(self.coordinator_of(site)).post(f"/api/studies/{self.pid}/subjects", json=body or None)
        return ok(r, "register patient")["code"]

    def subjects(self, as_: str = "data_manager") -> list[dict]:
        return ok(self.as_(as_).get(f"/api/studies/{self.pid}/subjects"), "list patients")

    def subject_codes(self, site: str | None = None) -> list[str]:
        return [s["code"] for s in self.subjects() if site is None or s["site"] == site]

    # -------------------------------------------------------- data entry
    def enter(self, subject: str, visit: str, readings: list[dict], by: str | None = None, reason: str | None = None):
        by = by or self.coordinator_of(self.site_of(subject))
        return self.as_(by).post("/api/data/enter", json=entry.payload(self.pid, subject, visit, readings, reason))

    def enter_one(self, subject: str, visit: str, field_name: str, value, repeat: int = 1, by: str | None = None,
                  reason: str | None = None):
        return self.enter(subject, visit, [entry.reading(field_name, value, repeat)], by, reason)

    def validate(self, subject: str, visit: str, readings: list[dict], by: str | None = None):
        by = by or self.coordinator_of(self.site_of(subject))
        return self.as_(by).post("/api/data/validate", json=entry.payload(self.pid, subject, visit, readings))

    def submit(self, subject: str, visit: str, by: str | None = None):
        by = by or self.coordinator_of(self.site_of(subject))
        return self.as_(by).post("/api/data/submit", json=entry.submit_body(self.pid, subject, visit))

    def enter_clean_visit(self, subject: str, visit: str, overrides: dict | None = None, submit: bool = True,
                          skip: tuple[str, ...] = ()) -> dict:
        """Enter a complete visit, and submit it unless told otherwise.
        Returns the submit response (or the enter response)."""
        body = ok(self.enter(subject, visit, entry.clean_visit(self.draft(), visit, overrides, skip)), "enter visit")
        return ok(self.submit(subject, visit), "submit visit") if submit else body

    def enter_all_visits(self, subject: str, visits: tuple[str, ...] | None = None) -> None:
        for visit in visits or forms.visits(self.draft()):
            if visit == "Early Termination":
                continue
            self.enter_clean_visit(subject, visit)

    # ------------------------------------------------------ sponsor side
    def rows(self, as_: str = "data_manager", **params) -> list[dict]:
        return ok(self.as_(as_).get(f"/api/protocols/{self.pid}/data", params=params), "list data")

    def row(self, subject: str, visit: str, field_name: str, repeat: int = 1, as_: str = "data_manager") -> dict:
        for r in self.rows(as_, visit=visit):
            if r["subject"] == subject and r["field"] == field_name and r["repeat"] == repeat:
                return r
        raise KeyError(f"no value for {subject} {visit} {field_name}#{repeat} visible to {as_}")

    def approve(self, ids: list[int], seen: dict | None = None):
        body = {"observation_ids": ids}
        if seen is not None:
            body["seen"] = seen
        return self.as_("data_manager").post(f"/api/protocols/{self.pid}/data/approve", json=body)

    def approve_everything(self) -> int:
        self.close_live_queries()
        ids = [r["id"] for r in self.rows() if r["status"] != "approved"]
        return ok(self.approve(ids), "approve everything")["approved"] if ids else 0

    def queries(self, as_: str = "data_manager", status: str | None = None) -> list[dict]:
        params = {"status": status} if status else None
        return ok(self.as_(as_).get("/api/queries", params=params), "list queries")

    def close_live_queries(self, reason: str = "Reviewed; no change needed") -> int:
        n = 0
        for q in self.queries():
            if q["status"] in ("open", "answered"):
                ok(self.as_("data_manager").post(f"/api/queries/{q['id']}/close", json={"reason": reason}), "close query")
                n += 1
        return n

    def raise_query(self, observation_id: int, text: str = "Please check this value", by: str = "data_manager"):
        return self.as_(by).post(f"/api/data/{observation_id}/queries", json={"text": text})

    def sign(self, subject: str, visit: str, password: str = accounts.PASSWORD, by: str = "investigator"):
        return self.as_(by).post(f"/api/protocols/{self.pid}/signoff",
                                 json={"subject_id": subject, "visit": visit, "password": password})

    def set_chain(self, monitor_review: bool = False, signature: bool = True):
        return self.as_("admin").put(f"/api/admin/chain/{self.pid}", json={
            "monitor_review_required": monitor_review, "investigator_signature_required": signature})

    def monitor_review(self, subject: str, visit: str):
        return self.as_("monitor").post(f"/api/protocols/{self.pid}/monitor-review",
                                        json={"subject_id": subject, "visit": visit})

    def lock_study(self, by: str = "data_manager"):
        return self.as_(by).post(f"/api/protocols/{self.pid}/study-lock")

    def dashboard(self, as_: str = "data_manager") -> dict:
        return ok(self.as_(as_).get(f"/api/dashboard/{self.pid}"), "dashboard")

    def add_result(self, visit_before: str | None, visit_after: str | None, field_visit: str, field_name: str,
                   kind: str = "endpoint", **extra) -> dict:
        body = {"label": f"{field_name} {kind}", "endpoint_concept": f"{field_name} {kind}", "kind": kind,
                "field_id": self.field_id(field_visit, field_name), "baseline_visit_id": visit_before,
                "analysis_visit_id": visit_after, **extra}
        return ok(self.as_("data_manager").post(f"/api/protocols/{self.pid}/sap", json=body), "add result")

    # ---------------------------------------------------------- lifetime
    def close(self) -> None:
        self.clients.close()


# ------------------------------------------------------------- builders

def _open(stage: str) -> World:
    if _ACTIVE:
        raise RuntimeError(
            f"a {_ACTIVE[0].stage!r} world is already open. One world owns the whole test database; "
            "use one world fixture per test module (see ecrf_testkit.worlds)")
    dbtools.wipe()
    with db.session() as s:
        demo.seed(s, accounts.PASSWORD)
    w = World(stage=stage)
    w.sites = {code: oid for code, oid in dbtools.org_ids().items() if code in accounts.SITE_CODES}
    _ACTIVE.append(w)
    return w


def _close(w: World) -> None:
    w.close()
    if w in _ACTIVE:
        _ACTIVE.remove(w)
    dbtools.wipe()


def _load_and_extract(w: World) -> None:
    builder = w.as_("builder")
    w.pid = ok(builder.post("/api/protocols/sample"), "load sample")["id"]
    ok(builder.post(f"/api/protocols/{w.pid}/extract"), "extract")


def _approve_all_fields(w: World) -> None:
    builder = w.as_("builder")
    draft = ok(builder.get(f"/api/protocols/{w.pid}/draft"), "read draft")["draft"]
    undecided = [{"visit": v, "name": f["name"], "status": "approved"}
                 for v, f in forms.walk(draft) if f["status"] != "approved"]
    ok(builder.post(f"/api/protocols/{w.pid}/review", json={"changes": undecided}), "approve fields")


def _lock_and_assign(w: World) -> None:
    dm = w.as_("data_manager")
    ok(dm.post(f"/api/protocols/{w.pid}/lock"), "lock form")
    for org_id in w.sites.values():
        ok(dm.post(f"/api/protocols/{w.pid}/sites", json={"site_org_id": org_id}), "assign site")


def _build(stage: str, patients_per_site: int = 2) -> World:
    w = _open(stage)
    try:
        if stage == "empty":
            return w
        _load_and_extract(w)
        if stage == "draft":
            return w
        _approve_all_fields(w)
        if stage == "reviewed":
            return w
        _lock_and_assign(w)
        if stage == "locked":
            return w
        if stage == "enrolled":
            for site in accounts.SITE_CODES:
                for _ in range(patients_per_site):
                    w.register(site)
            return w
        ok(w.as_("data_manager").post(f"/api/data/seed/{w.pid}"), "seed patients")
        if stage == "seeded":
            return w
        w.approve_everything()
        if stage == "approved":
            return w
        raise ValueError(f"unknown world stage {stage!r}")
    except BaseException:
        _close(w)
        raise


STAGES = ("empty", "draft", "reviewed", "locked", "enrolled", "seeded", "approved")


@contextmanager
def world(stage: str, **kw):
    w = _build(stage, **kw)
    try:
        yield w
    finally:
        _close(w)


def open_world(stage: str, **kw) -> World:
    """For code that cannot use `with`, such as a hypothesis state machine:
    pair every call with close_world()."""
    return _build(stage, **kw)


def close_world(w: World) -> None:
    _close(w)


def empty():
    return world("empty")


def draft():
    return world("draft")


def reviewed():
    return world("reviewed")


def locked():
    return world("locked")


def enrolled(patients_per_site: int = 2):
    return world("enrolled", patients_per_site=patients_per_site)


def seeded():
    return world("seeded")


def approved():
    return world("approved")


def active() -> World | None:
    return _ACTIVE[0] if _ACTIVE else None
