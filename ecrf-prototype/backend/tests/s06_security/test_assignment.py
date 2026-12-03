"""A study exists for a site only once the form is locked and the site is assigned."""

import pytest
from ecrf_testkit.clients import ok

pytestmark = [pytest.mark.api, pytest.mark.security]


def studies(w, who):
    return ok(w.as_(who).get("/api/studies"), "site studies")


def test_an_unlocked_study_is_invisible_to_every_site_account(fresh_draft):
    w = fresh_draft
    for who in ("site_coordinator", "site_data_entry", "investigator", "other_site_coordinator"):
        assert studies(w, who) == []
        assert w.as_(who).get(f"/api/protocols/{w.pid}/draft").status_code == 404
        assert w.as_(who).get(f"/api/studies/{w.pid}/subjects").status_code == 404
        assert ok(w.as_(who).get("/api/protocols"), "protocols") == []


def test_locking_alone_does_not_show_it(fresh_draft):
    w = fresh_draft
    from ecrf_testkit import worlds
    worlds._approve_all_fields(w)
    ok(w.as_("data_manager").post(f"/api/protocols/{w.pid}/lock"), "lock")
    assert studies(w, "site_coordinator") == []
    r = w.as_("site_coordinator").post(f"/api/studies/{w.pid}/subjects")
    assert r.status_code == 404


def test_assigning_one_site_shows_it_to_that_site_only(fresh_draft):
    w = fresh_draft
    from ecrf_testkit import worlds
    worlds._approve_all_fields(w)
    ok(w.as_("data_manager").post(f"/api/protocols/{w.pid}/lock"), "lock")
    ok(w.as_("data_manager").post(f"/api/protocols/{w.pid}/sites", json={"site_org_id": w.sites["BGH"]}), "assign")
    assert [s["id"] for s in studies(w, "site_coordinator")] == [w.pid]
    assert studies(w, "other_site_coordinator") == []
    assert w.register("BGH") == "BGH-001"
    assert w.as_("other_site_coordinator").post(f"/api/studies/{w.pid}/subjects").status_code == 404


def test_unassigning_a_site_with_no_patients_hides_the_study_again(fresh_locked):
    w = fresh_locked
    r = w.as_("data_manager").delete(f"/api/protocols/{w.pid}/sites/{w.sites['MRC']}")
    assert r.status_code == 200, r.text
    assert studies(w, "other_site_coordinator") == []
    assert [s["id"] for s in studies(w, "site_coordinator")] == [w.pid]


@pytest.mark.parametrize("who", ["builder", "monitor", "read_only", "site_coordinator", "investigator"])
def test_only_admin_and_data_manager_assign_sites(fresh_locked, who):
    w = fresh_locked
    r = w.as_(who).post(f"/api/protocols/{w.pid}/sites", json={"site_org_id": w.sites["BGH"]})
    assert r.status_code == 403


def test_a_sponsor_organisation_cannot_be_assigned_as_a_site(fresh_locked):
    from ecrf_testkit import dbtools
    w = fresh_locked
    r = w.as_("data_manager").post(f"/api/protocols/{w.pid}/sites", json={"site_org_id": dbtools.org_id("PHX")})
    assert r.status_code in (404, 409, 422), r.text
    assert dbtools.table_counts()["protocol_site"] == 2


def test_a_site_coordinator_registers_patients_numbered_per_site(fresh_locked):
    w = fresh_locked
    assert [w.register("BGH"), w.register("BGH"), w.register("MRC"), w.register("BGH")] == [
        "BGH-001", "BGH-002", "MRC-001", "BGH-003"]


@pytest.mark.parametrize("who", ["site_data_entry", "investigator", "data_manager", "admin", "monitor"])
def test_only_a_coordinator_registers_patients(fresh_locked, who):
    w = fresh_locked
    assert w.as_(who).post(f"/api/studies/{w.pid}/subjects").status_code == 403
    assert w.subjects() == []
