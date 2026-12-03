"""Two people working on the same value: the later write, an approval made
from a stale screen, and two queries raised at once."""

import pytest
from ecrf_testkit import branch, dbtools, forms
from ecrf_testkit.clients import ok

pytestmark = [pytest.mark.api, pytest.mark.concurrency]


class TestTwoBrowsers:
    def test_the_second_writer_overwrites_and_both_changes_are_in_the_history(self, fresh_seeded):
        w = fresh_seeded
        first, second = w.as_("site_coordinator"), w.clients.fresh("site_data_entry")
        try:
            body = {"protocol_id": w.pid, "subject_id": "BGH-001", "visit": "Screening", "reason": "re-measured",
                    "readings": [{"field_name": forms.WEIGHT, "repeat_num": 1, "value": 81.0}]}
            ok(first.post("/api/data/enter", json=body), "first writer")
            body["readings"][0]["value"] = 82.0
            ok(second.post("/api/data/enter", json=body), "second writer")
        finally:
            second.close()
        row = w.row("BGH-001", "Screening", forms.WEIGHT)
        assert float(row["value"]) == 82.0
        history = ok(w.as_("data_manager").get(f"/api/protocols/{w.pid}/data/{row['id']}/history"), "history")
        assert [(h["new_value"], h["changed_by"]) for h in history[-2:]] == [("81", "crc@bgh.demo"), ("82", "entry@bgh.demo")]

    @branch.gap("an approval names the values the reviewer saw, and is refused when one has changed since")
    def test_an_approval_from_a_stale_screen_is_refused(self, fresh_seeded):
        """The data manager opens the list, the site corrects a value, the data
        manager presses Approve on what they saw. They did not see the new value."""
        w = fresh_seeded
        row = w.row("BGH-001", "Screening", forms.WEIGHT)
        seen = {str(row["id"]): row["value"]}
        ok(w.enter_one("BGH-001", "Screening", forms.WEIGHT, 91.5, reason="corrected from source"), "site corrects")
        w.close_live_queries()
        r = w.approve([row["id"]], seen=seen)
        assert r.status_code == 409 and "changed" in r.json()["detail"], r.text
        assert w.row("BGH-001", "Screening", forms.WEIGHT)["status"] == "submitted"
        fresh = w.row("BGH-001", "Screening", forms.WEIGHT)
        assert ok(w.approve([row["id"]], seen={str(row["id"]): fresh["value"]}), "approve what is there now")["approved"] == 1

    def test_two_people_raising_a_query_on_one_value_leaves_one_query(self, fresh_seeded):
        w = fresh_seeded
        obs = w.row("BGH-001", "Screening", forms.WEIGHT)
        first = w.raise_query(obs["id"], "Please check", by="data_manager")
        second = w.raise_query(obs["id"], "Please check as well", by="monitor")
        assert sorted([first.status_code, second.status_code]) == [200, 409]
        assert len([q for q in w.queries() if q["observation_id"] == obs["id"]]) == 1

    def test_approving_the_same_values_twice_changes_nothing_the_second_time(self, fresh_seeded):
        w = fresh_seeded
        ids = [r["id"] for r in w.rows(visit="Screening") if r["subject"] == "BGH-001"]
        assert ok(w.approve(ids), "first")["approved"] == len(ids)
        first = {o.id: (o.status, o.approved_by, o.approved_at) for o in dbtools.observations(w.pid, subject="BGH-001", visit="Screening")}
        ok(w.approve(ids), "second")
        second = {o.id: (o.status, o.approved_by) for o in dbtools.observations(w.pid, subject="BGH-001", visit="Screening")}
        assert {k: v[:2] for k, v in first.items()} == second
        assert {v[0] for v in first.values()} == {"approved"}
