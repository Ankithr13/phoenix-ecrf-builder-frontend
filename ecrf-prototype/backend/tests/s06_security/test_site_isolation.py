"""A site sees its own patients and nobody else's, by every route that
returns patient-level data. The monitor is assigned one site and is held to
it the same way."""

import pytest
from ecrf_testkit import entry, forms
from ecrf_testkit.clients import ok

pytestmark = [pytest.mark.api, pytest.mark.security]

BGH_ACCOUNTS = ["site_coordinator", "site_data_entry", "investigator"]
SEES_ONLY = {"site_coordinator": "BGH", "site_data_entry": "BGH", "investigator": "BGH",
             "other_site_coordinator": "MRC", "monitor": "BGH"}
SEES_ALL = ["data_manager"]


def obs_id(w, subject):
    return w.row(subject, "Screening", forms.WEIGHT)["id"]


@pytest.mark.parametrize("who,site", sorted(SEES_ONLY.items()))
def test_value_listing_is_limited_to_the_site(seeded_world, who, site):
    rows = seeded_world.rows(who)
    assert rows and {r["site"] for r in rows} == {site}
    assert {r["subject"][:3] for r in rows} == {site}


def test_the_data_manager_sees_both_sites(seeded_world):
    assert {r["site"] for r in seeded_world.rows("data_manager")} == {"BGH", "MRC"}


@pytest.mark.parametrize("who,site", sorted(SEES_ONLY.items()))
def test_a_site_filter_cannot_widen_the_view(seeded_world, who, site):
    other = "MRC" if site == "BGH" else "BGH"
    assert seeded_world.rows(who, site=other) == []
    assert {r["site"] for r in seeded_world.rows(who, site=site)} == {site}


@pytest.mark.parametrize("who,site", sorted(SEES_ONLY.items()))
def test_patient_list_is_limited_to_the_site(seeded_world, who, site):
    w = seeded_world
    listed = ok(w.as_(who).get(f"/api/data/{w.pid}/subjects"), "patients with data")
    assert len(listed) == 10 and all(row["subject_id"].startswith(site) for row in listed)


def test_the_data_manager_lists_all_twenty_patients(seeded_world):
    w = seeded_world
    assert len(ok(w.as_("data_manager").get(f"/api/data/{w.pid}/subjects"), "patients")) == 20


@pytest.mark.parametrize("who", ["site_coordinator", "site_data_entry", "investigator", "monitor"])
def test_another_sites_value_history_is_not_found(seeded_world, who):
    w = seeded_world
    theirs, mine = obs_id(w, "MRC-001"), obs_id(w, "BGH-001")
    assert w.as_(who).get(f"/api/protocols/{w.pid}/data/{theirs}/history").status_code == 404
    assert w.as_(who).get(f"/api/protocols/{w.pid}/data/{mine}/history").status_code == 200


def test_not_found_looks_the_same_as_does_not_exist(seeded_world):
    """A site cannot tell another site's record from one that was never there."""
    w = seeded_world
    hidden = w.as_("site_coordinator").get(f"/api/protocols/{w.pid}/data/{obs_id(w, 'MRC-001')}/history")
    absent = w.as_("site_coordinator").get(f"/api/protocols/{w.pid}/data/99999999/history")
    assert (hidden.status_code, hidden.json()) == (absent.status_code, absent.json())


@pytest.mark.parametrize("who", ["site_coordinator", "site_data_entry"])
@pytest.mark.parametrize("route", ["enter", "validate"])
def test_a_site_cannot_write_or_validate_for_another_sites_patient(seeded_world, who, route):
    w = seeded_world
    body = entry.one(w.pid, "MRC-001", "Day 1", forms.WEIGHT, 71.2, reason="not my patient")
    r = w.as_(who).post(f"/api/data/{route}", json=body)
    assert r.status_code == 404 and "subject not found" in r.text
    assert w.row("MRC-001", "Day 1", forms.WEIGHT)["value"] != "71.2"


def test_a_site_cannot_submit_another_sites_visit(seeded_world):
    w = seeded_world
    r = w.as_("site_coordinator").post("/api/data/submit", json=entry.submit_body(w.pid, "MRC-001", "Day 1"))
    assert r.status_code == 404


@pytest.mark.parametrize("who", ["site_coordinator", "investigator", "monitor"])
def test_a_query_cannot_be_raised_on_another_sites_value(seeded_world, who):
    w = seeded_world
    r = w.as_(who).post(f"/api/data/{obs_id(w, 'MRC-001')}/queries", json={"text": "Please check this value"})
    assert r.status_code == 404
    assert w.queries() == []


def test_the_investigator_cannot_sign_for_another_site(seeded_world):
    w = seeded_world
    r = w.sign("MRC-001", "Screening")
    assert r.status_code == 404
    assert ok(w.as_("data_manager").get(f"/api/protocols/{w.pid}/signoffs"), "signoffs")["rows"] == []


def test_the_monitor_cannot_review_an_unassigned_site(seeded_world):
    assert seeded_world.monitor_review("MRC-001", "Screening").status_code == 404


@pytest.mark.parametrize("who,site", sorted(SEES_ONLY.items()))
def test_registered_patients_in_the_site_portal_route(seeded_world, who, site):
    w = seeded_world
    r = w.as_(who).get(f"/api/studies/{w.pid}/subjects")
    if r.status_code == 403:
        assert who == "monitor", "only a sponsor-side account is turned away from the site portal"
        return
    assert {s["site"] for s in r.json()} == {site}


LISTED_FORMS = ["Screening Assessments", "Baseline Assessments", "Week 4 Assessments", "Week 12 Assessments"]


@pytest.mark.parametrize("who,site", [("site_coordinator", "BGH"), ("other_site_coordinator", "MRC"), ("monitor", "BGH"),
                                      ("investigator", "BGH")])
@pytest.mark.parametrize("form", LISTED_FORMS)
def test_listing_and_its_export_contain_only_the_site(seeded_world, who, site, form):
    w = seeded_world
    other = "MRC" if site == "BGH" else "BGH"
    listing = ok(w.as_(who).get(f"/api/listing/{w.pid}/{form}"), "listing")
    assert listing["rows"], "the seeded study has data on this form"
    export = w.as_(who).get(f"/api/listing/{w.pid}/{form}/export")
    assert export.status_code == 200 and export.headers["content-type"].startswith("text/csv")
    for text in (str(listing), export.text):
        assert f"{site}-0" in text and f"{other}-0" not in text


def test_the_data_managers_export_has_both_sites(seeded_world):
    w = seeded_world
    text = w.as_("data_manager").get(f"/api/listing/{w.pid}/{LISTED_FORMS[0]}/export").text
    assert "BGH-001" in text and "MRC-001" in text


def test_an_unknown_form_is_not_found(seeded_world):
    w = seeded_world
    assert w.as_("data_manager").get(f"/api/listing/{w.pid}/No Such Form").status_code == 404


@pytest.mark.parametrize("who,site", [("site_coordinator", "BGH"), ("other_site_coordinator", "MRC"), ("monitor", "BGH"),
                                      ("investigator", "BGH")])
def test_dashboard_views_do_not_name_the_other_sites_patients(seeded_world, who, site):
    w = seeded_world
    other = "MRC" if site == "BGH" else "BGH"
    for path in (f"/api/dashboard/{w.pid}", f"/api/dashboard/{w.pid}/page-status", f"/api/dashboard/{w.pid}/queries"):
        r = w.as_(who).get(path)
        assert r.status_code == 200, path
        assert f"{other}-0" not in r.text, f"{path} shows {other} patients to {who}"


def test_page_status_counts_differ_by_scope(seeded_world):
    w = seeded_world
    everything = w.as_("data_manager").get(f"/api/dashboard/{w.pid}/page-status").text
    one_site = w.as_("site_coordinator").get(f"/api/dashboard/{w.pid}/page-status").text
    assert "MRC-0" in everything and "BGH-0" in everything and "MRC-0" not in one_site


@pytest.mark.parametrize("who", ["site_coordinator", "other_site_coordinator", "investigator", "site_data_entry"])
def test_sites_do_not_see_sponsor_working_views(seeded_world, who):
    w = seeded_world
    for path in ("checks", "comments", "form-history", "sites"):
        assert w.as_(who).get(f"/api/protocols/{w.pid}/{path}").status_code == 403


@pytest.mark.parametrize("who", sorted(SEES_ONLY))
def test_notifications_belong_to_the_reader(seeded_world, who):
    mine = ok(seeded_world.as_(who).get("/api/notifications"), "notifications")
    rows = mine if isinstance(mine, list) else mine.get("items", mine.get("notifications", []))
    for n in rows:
        assert "MRC-0" not in str(n) or SEES_ONLY[who] == "MRC"
