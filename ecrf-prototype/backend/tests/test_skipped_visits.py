"""Page status counts a visit as skipped when it has not been started but a
later visit for the same patient has data: a missing form, past due by the
patient's own progress rather than by a calendar window."""

from conftest import BGH
from test_lock_sites_data import entry, lock_and_assign, site_client, sponsor_draft


def test_a_visit_left_behind_counts_as_skipped(client, demo_accounts):
    pid = sponsor_draft()
    dm = lock_and_assign(pid, "BGH")
    site = site_client(BGH)
    code = site.post(f"/api/studies/{pid}/subjects").json()["code"]
    assert site.post("/api/data/enter", json=entry(pid, code, 128)).status_code == 200
    row = dm.get(f"/api/dashboard/{pid}/page-status").json()["sites"][0]["subjects"][0]
    visits = [f["visit"] for f in dm.get(f"/api/protocols/{pid}/draft").json()["draft"]["forms"]]
    # Data at Week 4 leaves every earlier visit behind; later ones are only not started.
    assert row["skipped"] == visits.index("Week 4") and row["skipped"] <= row["not_started"]


def test_no_data_means_nothing_skipped(client, demo_accounts):
    pid = sponsor_draft()
    dm = lock_and_assign(pid, "BGH")
    site = site_client(BGH)
    site.post(f"/api/studies/{pid}/subjects")
    row = dm.get(f"/api/dashboard/{pid}/page-status").json()["sites"][0]["subjects"][0]
    assert row["skipped"] == 0 and row["not_started"] == row["expected"]
