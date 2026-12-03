"""Each world is what its name says, and leaves nothing behind."""

import pytest
from ecrf_testkit import accounts, dbtools, entry, forms, worlds
from ecrf_testkit.plugin import class_world

from ecrf.storage import models

pytestmark = pytest.mark.api

draft_w = class_world("draft")
reviewed_w = class_world("reviewed")
locked_w = class_world("locked")
enrolled_w = class_world("enrolled")
seeded_w = class_world("seeded")
approved_w = class_world("approved")

EXPECTED_ROWS = {
    "empty": {"organisation": 3, "user": len(accounts.ACCOUNTS), "protocol": 0, "subject": 0, "observation": 0},
    "draft": {"protocol": 1, "ecrf_version": 1, "edit_check": 0, "protocol_site": 0},
    "reviewed": {"protocol": 1, "ecrf_version": 2, "edit_check": 0},
    "locked": {"protocol": 1, "protocol_site": 2, "subject": 0},
    "enrolled": {"subject": 4, "observation": 0},
    "seeded": {"subject": 20, "observation": 731, "query": 0},
    "approved": {"subject": 20, "observation": 731},
}


@pytest.mark.parametrize("stage", worlds.STAGES)
def test_stage_has_the_expected_rows_and_cleans_up(schema, stage):
    with worlds.world(stage) as w:
        assert worlds.active() is w
        counts = dbtools.table_counts()
        for table, n in EXPECTED_ROWS[stage].items():
            assert counts[table] == n, f"{stage}: {table} has {counts[table]} rows, expected {n}"
        if stage != "empty":
            assert w.pid is not None
    assert worlds.active() is None
    assert not {t: n for t, n in dbtools.table_counts().items() if n}, "a world left rows behind"


def test_a_second_world_is_refused_while_one_is_open(schema):
    with worlds.empty():
        with pytest.raises(RuntimeError, match="already open"):
            worlds.world("empty").__enter__()
    with worlds.empty():
        pass


def test_a_failed_build_still_cleans_up(schema):
    with pytest.raises(ValueError, match="unknown world stage"):
        worlds.world("nonsense").__enter__()
    assert worlds.active() is None
    assert not {t: n for t, n in dbtools.table_counts().items() if n}


def test_open_and_close_without_a_with_block(schema):
    w = worlds.open_world("empty")
    try:
        assert worlds.active() is w and dbtools.count(models.User) == len(accounts.ACCOUNTS)
    finally:
        worlds.close_world(w)
    assert worlds.active() is None and sum(dbtools.table_counts().values()) == 0


def test_unknown_stage_is_not_listed():
    assert "nonsense" not in worlds.STAGES
    assert worlds.STAGES[0] == "empty" and worlds.STAGES[-1] == "approved"


class TestDraft:
    def test_one_field_is_flagged_until_reviewed(self, draft_w):
        statuses = [f["status"] for _, f in forms.walk(draft_w.draft())]
        assert statuses.count("flagged") == 1

    def test_sample_visits(self, draft_w):
        assert forms.visits(draft_w.draft()) == list(forms.SAMPLE_VISITS)

    def test_field_lookup(self, draft_w):
        f = draft_w.field("Screening", forms.WEIGHT)
        assert f["type"] == "decimal" and f["unit"] == "kg"
        assert draft_w.field_id("Screening", forms.WEIGHT) == f["field_id"]
        assert forms.by_id(draft_w.draft(), f["field_id"])[1]["name"] == forms.WEIGHT

    def test_missing_field_is_a_clear_error(self, draft_w):
        with pytest.raises(KeyError, match="No Such Field"):
            draft_w.field("Screening", "No Such Field")


class TestReviewed:
    def test_every_field_is_approved(self, reviewed_w):
        assert {f["status"] for _, f in forms.walk(reviewed_w.draft())} == {"approved"}


class TestLocked:
    def test_form_is_locked_and_both_sites_assigned(self, locked_w):
        body = locked_w.draft_response()
        assert body["state"] == "locked" and body["locked_by"] == "dm@phoenix.demo"
        assert sorted(locked_w.sites) == ["BGH", "MRC"]
        assert dbtools.table_counts()["protocol_site"] == 2

    def test_each_coordinator_can_register_only_at_their_site(self, locked_w):
        code = locked_w.register("BGH")
        assert code.startswith("BGH-")
        assert locked_w.site_of(code) == "BGH"
        assert locked_w.coordinator_of("MRC") == "other_site_coordinator"


class TestEnrolled:
    def test_two_patients_per_site_and_nothing_entered(self, enrolled_w):
        assert len(enrolled_w.subject_codes("BGH")) == 2
        assert len(enrolled_w.subject_codes("MRC")) == 2
        assert enrolled_w.rows() == []

    def test_a_clean_visit_saves_and_raises_no_query(self, enrolled_w):
        subject = enrolled_w.subject_codes("BGH")[0]
        out = enrolled_w.enter_clean_visit(subject, "Screening")
        assert out["queries"] == []
        assert out["submitted"] > 0
        assert {r["status"] for r in enrolled_w.rows(visit="Screening")} == {"submitted"}

    def test_clean_visit_leaves_derived_fields_to_the_server(self, enrolled_w):
        d = enrolled_w.draft()
        sent = {r["field_name"] for r in entry.clean_visit(d, forms.FOUNDATION)}
        assert forms.BMI not in sent and "Age at consent" not in sent
        assert entry.computed_by_server(forms.fields(d, forms.FOUNDATION)) == {forms.BMI, "Age at consent"}
        assert {forms.WEIGHT, forms.HEIGHT} <= sent
        # Screening has weight and height but no BMI field, so nothing is derived there.
        assert entry.computed_by_server(forms.fields(d, "Screening")) == set()


class TestSeeded:
    def test_ten_patients_per_site(self, seeded_w):
        assert len(seeded_w.subject_codes("BGH")) == 10
        assert len(seeded_w.subject_codes("MRC")) == 10

    def test_everything_is_submitted_and_unqueried(self, seeded_w):
        assert dbtools.status_counts(seeded_w.pid) == {"submitted": 731}
        assert seeded_w.queries() == []

    def test_database_readers(self, seeded_w):
        pid = seeded_w.pid
        assert len(dbtools.observations(pid)) == 731
        assert len(dbtools.observations(pid, subject="BGH-001", visit="Screening")) > 0
        assert dbtools.queries(pid) == [] and dbtools.signoffs(pid) == []
        assert isinstance(dbtools.subject_ref(pid, "BGH-001"), int)
        assert dbtools.orphans("observation", "protocol_id", "protocol") == 0
        assert dbtools.orphans("subject", "site_org_id", "organisation") == 0

    def test_row_lookup(self, seeded_w):
        r = seeded_w.row("BGH-001", "Screening", forms.WEIGHT)
        assert r["subject"] == "BGH-001" and r["field"] == forms.WEIGHT
        with pytest.raises(KeyError):
            seeded_w.row("BGH-001", "Screening", "No Such Field")

    def test_site_staff_see_only_their_site(self, seeded_w):
        assert {r["subject"][:3] for r in seeded_w.rows("site_coordinator")} == {"BGH"}
        assert {r["subject"][:3] for r in seeded_w.rows("other_site_coordinator")} == {"MRC"}


class TestApproved:
    def test_every_value_is_approved(self, approved_w):
        assert dbtools.status_counts(approved_w.pid) == {"approved": 731}

    def test_nothing_is_left_to_approve(self, approved_w):
        assert approved_w.approve_everything() == 0


def test_wipe_empties_everything(schema):
    with worlds.empty():
        assert dbtools.count(models.User) == len(accounts.ACCOUNTS)
        dbtools.wipe()
        assert sum(dbtools.table_counts().values()) == 0
