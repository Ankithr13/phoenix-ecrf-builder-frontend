"""One value's life, driven in random order and compared with a model.

The model is the specification in a dozen lines: a new value is a draft; a
draft changes freely; a submitted value changes only with a reason and
stays submitted; an approved value does not change; every change leaves a
history row; drafts are invisible to the sponsor; a site never touches
another site's patient."""

from itertools import pairwise

import pytest
from ecrf_testkit import worlds
from hypothesis import settings
from hypothesis import strategies as st
from hypothesis.stateful import RuleBasedStateMachine, invariant, precondition, rule

pytestmark = [pytest.mark.api, pytest.mark.property, pytest.mark.stateful, pytest.mark.workflow]

VISIT, FIELD = "Day 1", "Weight"
SUBJECTS = st.sampled_from(["BGH-001", "MRC-001"])
VALUES = st.decimals(min_value=40, max_value=150, places=1).map(float)
REASONS = st.sampled_from(["typing error", "misread the scale", "source document corrected"])
SHORT_REASONS = st.sampled_from([None, "", "    ", "typo", "x"])


class Slot:
    def __init__(self):
        self.value, self.status, self.history = None, None, 0


class EntryMachine(RuleBasedStateMachine):
    def __init__(self):
        super().__init__()
        self.w = worlds.open_world("enrolled", patients_per_site=1)
        self.model = {"BGH-001": Slot(), "MRC-001": Slot()}

    def teardown(self):
        worlds.close_world(self.w)

    def _type(self, subject, value, reason=None):
        return self.w.enter_one(subject, VISIT, FIELD, value, reason=reason)

    @rule(subject=SUBJECTS, value=VALUES, reason=SHORT_REASONS)
    def type_a_value_without_a_real_reason(self, subject, value, reason):
        m = self.model[subject]
        r = self._type(subject, value, reason)
        same = m.value == value
        if m.status in (None, "draft") or same:
            assert r.status_code == 200, r.text
            if not same:
                m.history += 0 if m.status is None else 1
                m.value, m.status = value, "draft"
        elif m.status == "submitted":
            assert r.status_code == 422 and "needs a reason" in r.text
        else:
            assert r.status_code == 409 and "approved" in r.text

    @rule(subject=SUBJECTS, value=VALUES, reason=REASONS)
    def correct_with_a_reason(self, subject, value, reason):
        m = self.model[subject]
        r = self._type(subject, value, reason)
        same = m.value == value
        if m.status == "approved" and not same:
            assert r.status_code == 409
            return
        assert r.status_code == 200, r.text
        if not same:
            m.history += 0 if m.status is None else 1
            m.value = value
            m.status = m.status or "draft"

    @rule(subject=SUBJECTS)
    def submit(self, subject):
        m = self.model[subject]
        r = self.w.submit(subject, VISIT)
        if m.status is None:
            assert r.status_code == 422 and "Nothing has been entered" in r.text
        else:
            assert r.status_code == 200, r.text
            if m.status == "draft":
                m.status = "submitted"

    @precondition(lambda self: any(m.status == "submitted" for m in self.model.values()))
    @rule(subject=SUBJECTS)
    def approve(self, subject):
        m = self.model[subject]
        if m.status != "submitted":
            return
        row = self.w.row(subject, VISIT, FIELD)
        r = self.w.approve([row["id"]])
        assert r.status_code == 200 and r.json()["approved"] == 1, r.text
        m.status = "approved"

    @rule(subject=SUBJECTS, value=VALUES)
    def the_other_site_cannot_write(self, subject, value):
        intruder = "other_site_coordinator" if subject.startswith("BGH") else "site_coordinator"
        r = self.w.enter_one(subject, VISIT, FIELD, value, by=intruder, reason="not my patient")
        assert r.status_code in (403, 404), r.text

    @rule(subject=SUBJECTS, value=VALUES)
    def the_sponsor_cannot_type_values(self, subject, value):
        r = self.w.enter_one(subject, VISIT, FIELD, value, by="data_manager", reason="sponsor edit")
        assert r.status_code == 403

    def _site_row(self, subject):
        by = self.w.coordinator_of(self.w.site_of(subject))
        return next((r for r in self.w.rows(by, visit=VISIT) if r["subject"] == subject and r["field"] == FIELD), None)

    @invariant()
    def the_site_sees_what_the_model_holds(self):
        for subject, m in self.model.items():
            row = self._site_row(subject)
            if m.status is None:
                assert row is None
            else:
                assert row is not None and row["status"] == m.status and float(row["value"]) == m.value

    @invariant()
    def the_sponsor_sees_everything_but_drafts(self):
        seen = {r["subject"]: r for r in self.w.rows(visit=VISIT) if r["field"] == FIELD}
        for subject, m in self.model.items():
            assert (subject in seen) == (m.status in ("submitted", "approved"))
            if subject in seen:
                assert seen[subject]["status"] == m.status and float(seen[subject]["value"]) == m.value

    @invariant()
    def each_site_sees_only_its_own_patient(self):
        for by, site in (("site_coordinator", "BGH"), ("other_site_coordinator", "MRC")):
            assert {r["subject"][:3] for r in self.w.rows(by)} <= {site}

    @invariant()
    def history_has_one_row_per_change(self):
        for subject, m in self.model.items():
            row = self._site_row(subject)
            if row is None:
                continue
            by = self.w.coordinator_of(self.w.site_of(subject))
            h = self.w.as_(by).get(f"/api/protocols/{self.w.pid}/data/{row['id']}/history")
            assert h.status_code == 200
            rows = h.json()
            assert len(rows) == m.history
            if rows:
                assert float(rows[-1]["new_value"]) == m.value
                for earlier, later in pairwise(rows):
                    assert earlier["new_value"] == later["old_value"]


EntryMachine.TestCase.settings = settings(max_examples=10, stateful_step_count=18, deadline=None, derandomize=True)


@pytest.mark.slow
@pytest.mark.usefixtures("schema")
class TestEntryLifecycle(EntryMachine.TestCase):
    pass
