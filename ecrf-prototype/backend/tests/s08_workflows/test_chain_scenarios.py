"""The approval chain end to end, with and without its optional steps."""

import pytest
from ecrf_testkit import dbtools, forms
from ecrf_testkit.clients import ok

pytestmark = [pytest.mark.api, pytest.mark.workflow, pytest.mark.slow]

SUBJECT = "BGH-001"
VISITS = ("Screening", "Day 1", "Week 4", "Week 12")


def ids(w, subject, visit):
    return [r["id"] for r in w.rows(visit=visit) if r["subject"] == subject]


def statuses(w, subject, visit):
    return {r["status"] for r in w.rows(visit=visit) if r["subject"] == subject}


def lock_state(w):
    return ok(w.as_("data_manager").get(f"/api/protocols/{w.pid}/study-lock"), "study lock state")


class TestDefaultChain:
    """Signature required, monitor review not required."""

    def test_entry_to_signature(self, fresh_enrolled):
        w = fresh_enrolled
        s = w.subject_codes("BGH")[0]
        out = w.enter_clean_visit(s, "Screening", submit=False)
        assert out["saved"] > 0
        assert w.rows(visit="Screening") == [], "drafts are not the sponsor's business"
        assert w.sign(s, "Screening").status_code == 409, "nothing to sign before approval"
        assert w.submit(s, "Screening").json()["queries"] == []
        assert statuses(w, s, "Screening") == {"submitted"}
        refused = w.sign(s, "Screening")
        assert refused.status_code == 409 and "must be approved" in refused.text
        assert ok(w.approve(ids(w, s, "Screening")), "approve")["approved"] == len(ids(w, s, "Screening"))
        signed = ok(w.sign(s, "Screening"), "sign")
        assert signed
        rows = ok(w.as_("data_manager").get(f"/api/protocols/{w.pid}/signoffs"), "signoffs")["rows"]
        assert [(r["subject"], r["visit"], r["signed_by"]) for r in rows] == [(s, "Screening", "pi@bgh.demo")]

    def test_the_signature_needs_the_investigators_own_password(self, fresh_seeded):
        w = fresh_seeded
        w.approve(ids(w, SUBJECT, "Screening"))
        wrong = w.sign(SUBJECT, "Screening", password="not-my-password")
        assert wrong.status_code == 403 and "password is not correct" in wrong.text
        assert dbtools.signoffs(w.pid) == []
        assert w.sign(SUBJECT, "Screening").status_code == 200
        again = w.sign(SUBJECT, "Screening")
        assert again.status_code == 409 and "already signed" in again.text

    def test_an_open_query_on_the_patient_blocks_the_signature(self, fresh_seeded):
        w = fresh_seeded
        w.approve(ids(w, SUBJECT, "Screening"))
        day1 = w.row(SUBJECT, "Day 1", forms.WEIGHT)
        q = ok(w.raise_query(day1["id"]), "raise")
        r = w.sign(SUBJECT, "Screening")
        assert r.status_code == 409 and "queries" in r.text
        ok(w.as_("data_manager").post(f"/api/queries/{q['id']}/close", json={"reason": "resolved"}), "close")
        assert w.sign(SUBJECT, "Screening").status_code == 200

    def test_a_change_after_signing_undoes_the_signature(self, fresh_seeded):
        w = fresh_seeded
        w.approve(ids(w, SUBJECT, "Screening"))
        ok(w.sign(SUBJECT, "Screening"), "sign")
        weight = w.row(SUBJECT, "Screening", forms.WEIGHT)
        frozen = w.enter_one(SUBJECT, "Screening", forms.WEIGHT, 88.8, reason="late correction")
        assert frozen.status_code == 409, "an approved value is frozen until the sponsor asks"
        q = ok(w.raise_query(weight["id"], "Please re-check the weight"), "sponsor reopens")
        fixed = w.as_("site_coordinator").post(f"/api/queries/{q['id']}/answer",
                                               json={"text": "Corrected from source", "new_value": 88.8})
        assert fixed.status_code == 200
        row = w.row(SUBJECT, "Screening", forms.WEIGHT)
        assert float(row["value"]) == 88.8 and row["status"] == "submitted"
        signoff = dbtools.signoffs(w.pid)[0]
        assert signoff.invalidated_at is not None
        ok(w.as_("data_manager").post(f"/api/queries/{q['id']}/close", json={}), "close")
        # Saving the correction ran the edit checks on the visit again; the seeded
        # visit leaves optional-looking gaps that now come back as system queries.
        raised_by_checks = [x for x in w.queries(status="open") if x["subject"] == SUBJECT]
        assert raised_by_checks and {x["raised_by"] for x in raised_by_checks} == {"system"}
        w.close_live_queries()
        ok(w.approve([row["id"]]), "approve again")
        ok(w.sign(SUBJECT, "Screening"), "sign again")
        assert len(dbtools.signoffs(w.pid)) == 2

    def test_study_lock_needs_everything_approved_and_signed(self, fresh_seeded):
        from ecrf_testkit import accounts
        if "other_investigator" not in accounts.BY_KEY:
            pytest.skip("Not on this branch: an investigator at the second site, to sign its visits")
        w = fresh_seeded
        blocked = w.lock_study()
        assert blocked.status_code == 409 and blocked.json()["detail"]["blockers"]
        w.approve_everything()
        still = w.lock_study()
        assert still.status_code == 409, "approved but not signed"
        for subject in w.subject_codes():
            pi = "investigator" if subject.startswith("BGH") else "other_investigator"
            for visit in VISITS:
                if ids(w, subject, visit):
                    ok(w.sign(subject, visit, by=pi), f"sign {subject} {visit}")
        assert lock_state(w)["blockers"] == []
        ok(w.lock_study(), "lock the study")
        assert lock_state(w)["locked"] is True

    def test_nothing_changes_after_the_study_is_locked(self, fresh_seeded):
        w = fresh_seeded
        ok(w.set_chain(signature=False), "signature not required")
        w.approve_everything()
        ok(w.lock_study(), "lock the study")
        before = dbtools.table_counts()
        refusals = [
            w.enter_one("BGH-001", "Early Termination", forms.WEIGHT, 70.0),
            w.as_("site_coordinator").post(f"/api/studies/{w.pid}/subjects"),
            w.raise_query(w.row(SUBJECT, "Screening", forms.WEIGHT)["id"]),
            w.as_("data_manager").post("/api/queries", json={"protocol_id": w.pid, "text": "x", "subject_code": SUBJECT}),
        ]
        assert [r.status_code for r in refusals] == [409] * len(refusals), [r.text[:80] for r in refusals]
        after = dbtools.table_counts()
        assert dbtools.changed_tables(before, after, ignore=("session",)) == {}
        again = ok(w.lock_study(), "locking twice is harmless")
        assert lock_state(w)["locked"] is True and again


class TestMonitorReviewRequired:
    def test_approval_waits_for_the_monitor(self, fresh_seeded):
        w = fresh_seeded
        ok(w.set_chain(monitor_review=True), "switch on monitor review")
        waiting = w.approve(ids(w, SUBJECT, "Screening"))
        assert waiting.status_code == 409 and "unreviewed" in waiting.json()["detail"]
        ok(w.monitor_review(SUBJECT, "Screening"), "monitor reviews")
        assert statuses(w, SUBJECT, "Screening") == {"monitor_reviewed"}
        assert ok(w.approve(ids(w, SUBJECT, "Screening")), "approve")["approved"] > 0
        assert statuses(w, SUBJECT, "Screening") == {"approved"}

    def test_reviewing_twice_is_refused(self, fresh_seeded):
        w = fresh_seeded
        ok(w.set_chain(monitor_review=True), "switch on")
        ok(w.monitor_review(SUBJECT, "Screening"), "first review")
        again = w.monitor_review(SUBJECT, "Screening")
        assert again.status_code == 409 and "Nothing at this visit is waiting" in again.text

    def test_a_correction_after_review_needs_review_again(self, fresh_seeded):
        w = fresh_seeded
        ok(w.set_chain(monitor_review=True), "switch on")
        ok(w.monitor_review(SUBJECT, "Screening"), "review")
        ok(w.enter_one(SUBJECT, "Screening", forms.WEIGHT, 77.7, reason="misread scale"), "site corrects")
        assert w.row(SUBJECT, "Screening", forms.WEIGHT)["status"] == "submitted"
        r = w.approve(ids(w, SUBJECT, "Screening"))
        assert r.status_code == 409
        w.close_live_queries()
        ok(w.monitor_review(SUBJECT, "Screening"), "review the correction")
        assert ok(w.approve(ids(w, SUBJECT, "Screening")), "approve")["approved"] > 0

    def test_the_other_sites_patients_wait_for_a_monitor_who_covers_them(self, fresh_seeded):
        w = fresh_seeded
        ok(w.set_chain(monitor_review=True), "switch on")
        assert w.monitor_review("MRC-001", "Screening").status_code == 404
        assert w.approve(ids(w, "MRC-001", "Screening")).status_code == 409


class TestSignatureNotRequired:
    def test_signing_is_refused_and_the_lock_does_not_wait_for_it(self, fresh_seeded):
        w = fresh_seeded
        ok(w.set_chain(signature=False), "switch off signature")
        w.approve_everything()
        r = w.sign(SUBJECT, "Screening")
        assert r.status_code == 409 and "does not use investigator sign-off" in r.text
        ok(w.lock_study(), "lock without signatures")
