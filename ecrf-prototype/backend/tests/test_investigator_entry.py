"""An admin can delegate data entry to an investigator: an option, off by
default. (Phoenix's roles document gives data entry "when delegated/configured"
to the Sub-Investigator, not the Principal Investigator.)"""

from conftest import ADMIN, BGH, PI
from sqlalchemy import select
from test_admin import _actions
from test_lock_sites_data import _org_id, entry, lock_and_assign, site_client, sponsor_draft, submit

from ecrf import notify
from ecrf.storage import db
from ecrf.storage.models import User


def _user_id(admin, email: str) -> int:
    return next(u["id"] for u in admin.get("/api/admin/users").json() if u["email"] == email)


def test_a_delegated_investigator_enters_and_submits_data(client, demo_accounts):
    pid = sponsor_draft()
    lock_and_assign(pid, "BGH")
    site_client(BGH).post(f"/api/studies/{pid}/subjects")
    pi, admin = site_client(PI), site_client(ADMIN)
    pi_id = _user_id(admin, PI)

    # By default an investigator reviews and signs, and cannot enter.
    assert "data.enter" not in pi.get("/api/auth/me").json()["permissions"]
    assert pi.post("/api/data/enter", json=entry(pid, "BGH-001", 130)).status_code == 403

    r = admin.patch(f"/api/admin/users/{pi_id}", json={"data_entry_delegated": True})
    assert r.status_code == 200 and r.json()["data_entry_delegated"] is True
    assert _actions(PI)[-1] == "data_entry_delegated"

    perms = pi.get("/api/auth/me").json()["permissions"]
    assert {"data.enter", "data.submit", "signoff.sign"} <= set(perms), "enters as well as signs"
    assert "subject.create" not in perms, "registering patients stays with the coordinator"
    assert pi.post("/api/data/enter", json=entry(pid, "BGH-001", 130)).status_code == 200
    submit(pi, pid, "BGH-001")
    assert pi.post(f"/api/studies/{pid}/subjects").status_code == 403

    # Notifications meant for whoever enters data now reach this investigator too.
    with db.session() as s:
        assert PI in [u.email for u in notify._people(s, _org_id("BGH"), "data.enter")]

    # Withdrawn: back to signing only, and the removal is recorded.
    assert admin.patch(f"/api/admin/users/{pi_id}", json={"data_entry_delegated": False}).json()["data_entry_delegated"] is False
    assert _actions(PI)[-1] == "data_entry_withdrawn"
    assert pi.post("/api/data/enter", json=entry(pid, "BGH-001", 131)).status_code == 403


def test_only_investigators_can_be_delegated_and_a_role_change_ends_it(client, demo_accounts):
    admin = site_client(ADMIN)
    # A coordinator enters data already; delegating one is a mistake, not a no-op.
    assert admin.patch(f"/api/admin/users/{_user_id(admin, BGH)}", json={"data_entry_delegated": True}).status_code == 422

    new = admin.post("/api/admin/users", json={"email": "pi2@bgh.demo", "name": "Second PI",
                                               "org_id": _org_id("BGH"), "role": "investigator"}).json()["user"]
    assert new["data_entry_delegated"] is False, "off until an admin turns it on"
    assert admin.patch(f"/api/admin/users/{new['id']}", json={"data_entry_delegated": True}).status_code == 200
    moved = admin.patch(f"/api/admin/users/{new['id']}", json={"role": "site_coordinator"}).json()
    assert moved["role"] == "site_coordinator" and moved["data_entry_delegated"] is False
    assert _actions("pi2@bgh.demo")[-2:] == ["role_changed", "data_entry_withdrawn"]
    with db.session() as s:
        assert s.scalars(select(User).where(User.email == "pi2@bgh.demo")).one().data_entry_delegated is False
