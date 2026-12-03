"""Checks through the API: generated at lock, raised as queries, managed by role."""

from collections import Counter

import pytest
from ecrf_testkit import branch, entry, forms
from ecrf_testkit.clients import ok
from ecrf_testkit.plugin import class_world

pytestmark = pytest.mark.api

locked_w = class_world("locked")
enrolled_w = class_world("enrolled", patients_per_site=3)
draft_w = class_world("draft")


def checks(w, as_="data_manager"):
    return ok(w.as_(as_).get(f"/api/protocols/{w.pid}/checks"), "list checks")


class TestGeneratedAtLock:
    def test_the_sample_form_gets_126(self, locked_w):
        rows = checks(locked_w)
        assert len(rows) == 126
        assert all(r["origin"] == "builtin" and r["enabled"] for r in rows)

    def test_counts_by_code(self, locked_w):
        c = Counter(r["code"] for r in checks(locked_w))
        d = locked_w.draft()
        assert c["EC-001"] == c["EC-002"] == c["EC-003"] == c["EC-004"] == 1
        assert c["EC-005"] == len(forms.SAMPLE_MODEL_VISITS)
        assert c["EC-006"] == len(forms.with_range(d))
        assert c["EC-007"] == 5, "every visit of the sample has both pressures"
        assert c["FMT"] == len(forms.of_type(d, "integer", "decimal", "date"))

    def test_owners_and_severity(self, locked_w):
        for r in checks(locked_w):
            assert r["severity"] == ("hard" if r["code"] == "FMT" else "soft")
            assert r["owner"]
        owners = {r["code"]: r["owner"] for r in checks(locked_w)}
        assert owners["EC-005"] == "Site" and owners["EC-003"] == "DM/Monitor" and owners["REQ"] == "DM"

    def test_every_check_names_fields_on_the_form(self, locked_w):
        ids = {f["field_id"] for _, f in forms.walk(locked_w.draft())}
        for r in checks(locked_w):
            assert set(r["field_ids"]) <= ids

    @pytest.mark.parametrize("who", ["admin", "builder", "data_manager", "monitor", "read_only"])
    def test_sponsor_roles_can_read_them(self, locked_w, who):
        assert len(checks(locked_w, who)) == 126


class TestFiringAsQueries:
    """One patient per rule, so the queries do not mix."""

    def _queries_for(self, w, subject):
        return [q for q in w.queries() if q["subject"] == subject]

    def test_a_clean_visit_raises_nothing(self, enrolled_w):
        s = enrolled_w.subject_codes("BGH")[0]
        assert enrolled_w.enter_clean_visit(s, "Screening")["queries"] == []

    @pytest.mark.parametrize("side", ["above", "below"])
    def test_out_of_range_raises_ec006_on_that_value(self, enrolled_w, side):
        w = enrolled_w
        s = w.subject_codes("BGH")[1 if side == "above" else 2]
        f = w.field("Screening", forms.WEIGHT)
        bad = entry.out_of_range(f, side)
        out = w.enter_clean_visit(s, "Screening", overrides={forms.WEIGHT: bad})
        assert [q["code"] for q in out["queries"]] == ["EC-006"]
        assert "Weight is outside the expected range 2 to 300" in out["queries"][0]["text"]
        q = next(q for q in self._queries_for(w, s) if q["check_code"] == "EC-006")
        assert q["field"] == forms.WEIGHT and q["status"] == "open" and float(q["value"]) == bad
        assert q["raised_by"] == "system"

    @branch.gap("every reading is compared, so a problem in the second reading is found")
    def test_diastolic_not_below_systolic_raises_ec007_per_reading(self, enrolled_w):
        w = enrolled_w
        s = w.subject_codes("MRC")[0]
        out = w.enter_clean_visit(s, "Screening", overrides={(forms.DBP, 2): 140, (forms.SBP, 2): 120})
        assert [q["code"] for q in out["queries"]] == ["EC-007"]
        q = next(q for q in self._queries_for(w, s) if q["check_code"] == "EC-007")
        assert q["field"] == forms.DBP and q["repeat"] == 2

    def test_missing_required_values_raise_req(self, enrolled_w):
        w = enrolled_w
        s = w.subject_codes("MRC")[1]
        out = w.enter_clean_visit(s, "Screening", skip=(forms.WEIGHT, "Position"))
        assert sorted(q["text"] for q in out["queries"]) == ["Position is missing.", "Weight is missing."]
        assert {q["code"] for q in out["queries"]} == {"REQ"}

    def test_a_missing_visit_date_raises_ec005(self, enrolled_w):
        w = enrolled_w
        s = w.subject_codes("MRC")[2]
        out = w.enter_clean_visit(s, "Day 1", skip=(forms.VISIT_DATE,))
        assert [(q["code"], q["text"]) for q in out["queries"]] == [
            ("EC-005", "Enter visit date or document visit not performed.")]

    def test_system_queries_are_visible_to_the_site(self, enrolled_w):
        s = enrolled_w.subject_codes("MRC")[2]
        mine = [q for q in enrolled_w.queries("other_site_coordinator") if q["subject"] == s]
        assert mine and all(q["site"] == "MRC" for q in mine)
        assert not [q for q in enrolled_w.queries("site_coordinator") if q["subject"] == s]


class TestHardChecks:
    @pytest.mark.parametrize("field,kind", [(forms.WEIGHT, "decimal"), (forms.SBP, "integer"), (forms.VISIT_DATE, "date")])
    def test_a_value_of_the_wrong_type_is_refused_and_nothing_is_saved(self, enrolled_w, field, kind):
        w = enrolled_w
        s = w.subject_codes("BGH")[0]
        for bad in entry.WRONG_TYPE[kind]:
            r = w.enter_one(s, "Week 4" if field != forms.WEIGHT else "Week 12", field, bad)
            assert r.status_code == 422, (bad, r.text)
            assert f"{field}#1" in r.json()["detail"]["errors"]
        assert not [r for r in w.rows("site_coordinator") if r["subject"] == s and r["visit"] in ("Week 4", "Week 12")]

    def test_one_bad_value_refuses_the_whole_request(self, enrolled_w):
        w = enrolled_w
        s = w.subject_codes("BGH")[0]
        readings = entry.clean_visit(w.draft(), "Early Termination", overrides={forms.WEIGHT: "heavy"})
        r = w.enter(s, "Early Termination", readings)
        assert r.status_code == 422 and list(r.json()["detail"]["errors"]) == ["Weight#1"]
        assert not [x for x in w.rows("site_coordinator") if x["subject"] == s and x["visit"] == "Early Termination"]

    def test_validate_reports_the_same_without_saving(self, enrolled_w):
        w = enrolled_w
        s = w.subject_codes("BGH")[0]
        r = w.validate(s, "Early Termination", [entry.reading(forms.WEIGHT, "heavy")])
        assert r.status_code == 200
        body = r.json()
        assert body["ok"] is False and "Weight#1" in body["errors"]


CAN_MANAGE = branch.has_route("post", "/api/protocols/{protocol_id}/checks")


@branch.skip_unless(CAN_MANAGE, "adding, editing and trying checks through the API")
class TestManaging:
    def _weight_id(self, w):
        return w.field_id("Screening", forms.WEIGHT)

    def test_trying_a_check_saves_nothing(self, locked_w):
        w = locked_w
        fid = self._weight_id(w)
        before = len(checks(w))
        body = {"type": "range", "field_ids": [fid], "logic": {"min": 40, "max": 150}}
        for value, passes in [(70, True), (39.9, False), (150, True), (150.1, False), (None, True)]:
            r = ok(w.as_("data_manager").post(f"/api/protocols/{w.pid}/checks/test", json={**body, "sample": {fid: value}}), "try")
            assert r["passes"] is passes
        assert len(checks(w)) == before

    def test_a_manual_check_is_not_evaluated(self, locked_w):
        r = ok(locked_w.as_("data_manager").post(f"/api/protocols/{locked_w.pid}/checks/test",
                                                 json={"type": "manual", "field_ids": [self._weight_id(locked_w)]}), "try")
        assert r["passes"] is None

    @pytest.mark.parametrize("body,message", [
        ({"type": "telepathy"}, "Check type must be one of"),
        ({"message": "   "}, "needs the message"),
        ({"severity": "fatal"}, "Severity is soft or hard"),
        ({"severity": "hard"}, "Only format checks can be hard"),
        ({"field_ids": []}, "at least one field"),
        ({"field_ids": ["not-a-field"]}, "at least one field"),
        ({"type": "cross_field", "logic": {"a": "FID"}}, "needs both fields"),
        ({"type": "cross_field", "logic": {"a": "FID", "b": "FID", "op": "~"}}, "compares with one of"),
        ({"type": "temporal", "logic": {"a": "FID", "b": "FID", "op": "<"}}, "compares with one of"),
        ({"type": "cross_field", "logic": {"a": "FID", "b": "nope"}}, "Unknown field in logic"),
    ])
    def test_a_malformed_check_is_refused(self, locked_w, body, message):
        w = locked_w
        fid = self._weight_id(w)
        base = {"type": "range", "field_ids": [fid], "message": "Weight looks wrong", "logic": {"min": 40}}
        merged = {**base, **body}
        merged = __import__("json").loads(__import__("json").dumps(merged).replace("FID", fid))
        before = len(checks(w))
        r = w.as_("data_manager").post(f"/api/protocols/{w.pid}/checks", json=merged)
        assert r.status_code == 422 and message in r.text, r.text
        assert len(checks(w)) == before

    @pytest.mark.parametrize("who,status", [("builder", 403), ("monitor", 403), ("read_only", 403),
                                            ("site_coordinator", 403), ("investigator", 403), ("anonymous", 401)])
    def test_after_the_lock_only_a_data_manager_adds_checks(self, locked_w, who, status):
        w = locked_w
        body = {"type": "range", "field_ids": [self._weight_id(w)], "message": "Weight looks wrong", "logic": {"min": 40}}
        r = w.as_(who).post(f"/api/protocols/{w.pid}/checks", json=body)
        assert r.status_code in (status, 404), r.text

    def test_a_builtin_format_check_cannot_be_switched_off(self, locked_w):
        w = locked_w
        fmt = next(r for r in checks(w) if r["code"] == "FMT")
        r = w.as_("data_manager").patch(f"/api/protocols/{w.pid}/checks/{fmt['id']}", json={"enabled": False, "reason": "testing"})
        assert r.status_code == 422 and "stays on" in r.text

    def test_an_unknown_check_is_not_found(self, locked_w):
        r = locked_w.as_("data_manager").patch(f"/api/protocols/{locked_w.pid}/checks/999999", json={"enabled": False})
        assert r.status_code == 404


class TestBeforeTheLock:
    def test_there_are_none_before_the_lock(self, draft_w):
        assert checks(draft_w, "builder") == []

    @branch.skip_unless(CAN_MANAGE, "adding checks through the API")
    def test_before_the_lock_the_builder_manages_checks(self, draft_w):
        w = draft_w
        fid = w.field_id("Screening", forms.WEIGHT)
        body = {"type": "range", "field_ids": [fid], "message": "Weight looks wrong", "logic": {"min": 40, "max": 150}}
        assert w.as_("data_manager").post(f"/api/protocols/{w.pid}/checks", json=body).status_code == 403
        made = ok(w.as_("builder").post(f"/api/protocols/{w.pid}/checks", json=body), "add check")
        assert made["code"] == "CUSTOM-1" and made["origin"] == "custom" and made["enabled"] is True
        again = ok(w.as_("builder").post(f"/api/protocols/{w.pid}/checks", json=body), "add check")
        assert again["code"] == "CUSTOM-2"
