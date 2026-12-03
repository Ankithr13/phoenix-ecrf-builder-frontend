"""Edges of ecrf.quality, and the reports on a study in the database."""

from datetime import date, datetime
from itertools import pairwise

import pytest
from ecrf_testkit import builders as b
from ecrf_testkit import dbtools, forms
from ecrf_testkit.clients import ok

from ecrf import quality
from ecrf.storage import db

pytestmark = [pytest.mark.feature]

NEAR_MISSES = [
    "Subject BGH-001", "Week 4 to Week 8", "QTcF 431 ms", "kit 4471-B", "PD-0042", "2026-01-05", "10:30", "120/80",
    "Dr Okafor reviewed", "ext 2241", "lot 2024-11-07", "version 3.2", "1-2-3", "born preterm", "DOB not recorded",
    "MRN not available", "at example dot org", "5 minutes of rest", "Street lighting outside the clinic",
]


@pytest.mark.parametrize("text", NEAR_MISSES)
def test_things_that_look_a_little_like_identifiers_but_are_not(text):
    assert quality.scan_text(text) == []


@pytest.mark.parametrize("text", [None, "", "   "])
def test_nothing_to_scan(text):
    assert quality.scan_text(text) == []


def test_where_is_carried_on_each_finding():
    found = quality.scan_text("write to a@example.org", "BGH-001 / Day 1 / Comments")
    assert [(f.kind, f.where) for f in found] == [("email", "BGH-001 / Day 1 / Comments")]


def test_a_national_id_is_not_also_reported_as_a_phone_number():
    assert [f.kind for f in quality.scan_text("ID 078-05-1120 on file")] == ["national_id"]


@pytest.mark.parametrize("days,name", [(0, "0-7 days"), (7, "0-7 days"), (8, "8-14 days"), (14, "8-14 days"),
                                       (15, "15-30 days"), (30, "15-30 days"), (31, "over 30 days"), (10_000, "over 30 days"),
                                       (-3, "0-7 days")])
def test_bucket_edges(days, name):
    assert quality.bucket(days) == name


def test_buckets_cover_every_age_without_gaps():
    edges = [(lo, hi) for _, lo, hi in quality.AGE_BUCKETS]
    assert edges[0][0] == 0
    for (_, hi), (lo, _) in pairwise(edges):
        assert lo == hi + 1


def test_aging_accepts_datetimes():
    out = quality.aging([{"status": "open", "raised_at": datetime(2026, 6, 1, 23, 59), "site": "BGH"}], date(2026, 6, 15))
    assert out["buckets"]["8-14 days"] == 1 and out["oldest_days"] == 14


DRAFT = b.draft([b.visit("Screening", [b.number("Weight", 2, 300, "kg"), b.text("Comments", required=False),
                                       b.number("Rejected", 0, 1, "mg", status="rejected")])])


@pytest.mark.parametrize("header", ["subject,visit,field,value", "visit,field,repeat,value", "a,b,c", ""])
def test_a_file_without_the_columns_is_one_clear_error(header):
    problems = quality.validate_import(header + "\nx,y,z\n", DRAFT)
    assert len(problems) == 1 and problems[0].code == "columns" and problems[0].line == 1


def test_column_names_ignore_case_and_order_and_extra_columns_are_fine():
    text = "Value,REPEAT,Field,Visit,Subject,Note\n70.5,1,Weight,Screening,BGH-001,ok\n"
    assert quality.validate_import(text, DRAFT) == []


def test_a_blank_repeat_means_the_first_reading():
    assert quality.validate_import("subject,visit,field,repeat,value\nBGH-001,Screening,Weight,,70.5\n", DRAFT) == []


def test_a_rejected_field_is_not_on_the_form():
    problems = quality.validate_import("subject,visit,field,repeat,value\nBGH-001,Screening,Rejected,1,0.5\n", DRAFT)
    assert [p.code for p in problems] == ["field"]


def test_without_a_subject_list_any_subject_is_accepted_but_not_a_blank_one():
    text = "subject,visit,field,repeat,value\nANY-123,Screening,Weight,1,70\n,Screening,Weight,1,70\n"
    assert [(p.line, p.code) for p in quality.validate_import(text, DRAFT)] == [(3, "subject")]


def test_an_empty_file_with_only_a_header_is_clean():
    assert quality.validate_import("subject,visit,field,repeat,value\n", DRAFT) == []
    assert quality.summarise([]) == {"errors": 0, "warnings": 0, "by_code": {}, "loadable": True}


def test_messages_say_what_and_where():
    text = "subject,visit,field,repeat,value\nBGH-001,Screening,Weight,1,999\nBGH-001,Screening,Weight,1,70\n"
    problems = quality.validate_import(text, DRAFT)
    assert [p.message for p in problems] == ["Weight 999 is outside 2 to 300", "the same value as line 2"]
    assert quality.as_dicts(problems)[0] == {"line": 2, "severity": "warning", "code": "range",
                                             "message": "Weight 999 is outside 2 to 300"}


@pytest.fixture(scope="class")
def study(schema):
    from ecrf_testkit import worlds
    with worlds.seeded() as w:
        ok(w.enter_one("BGH-001", "Day 1", "Adverse Event Term", "Headache, call Mrs Okonkwo on 617-555-0142",
                       reason="added detail"), "enter")
        ok(w.enter_one("MRC-002", "Day 1", "Adverse Event Term", "Nausea", reason="added detail"), "enter")
        obs = w.row("BGH-002", "Screening", forms.WEIGHT)
        ok(w.raise_query(obs["id"], "Please confirm with j.avery@example.org"), "raise")
        ok(w.raise_query(w.row("MRC-001", "Screening", forms.WEIGHT)["id"], "Please confirm this weight"), "raise")
        yield w


@pytest.mark.api
class TestOnAStudy:
    def test_scan_finds_what_was_typed_and_says_where(self, study):
        with db.session() as s:
            found = quality.scan_study(s, study.pid)
        assert sorted((f.kind, f.where) for f in found) == [
            ("email", f"query {study.queries()[0]['id']} text") if "example.org" in study.queries()[0]["text"]
            else ("email", f"query {study.queries()[1]['id']} text"),
            ("phone", "BGH-001 / Day 1 / Adverse Event Term"), ("titled_name", "BGH-001 / Day 1 / Adverse Event Term")]

    def test_scanning_and_aging_write_nothing(self, study):
        before = dbtools.table_counts()
        with db.session() as s:
            quality.scan_study(s, study.pid)
            quality.study_aging(s, study.pid, date.today())
        assert dbtools.table_counts() == before

    def test_aging_counts_the_live_queries_by_site(self, study):
        with db.session() as s:
            out = quality.study_aging(s, study.pid, date.today())
        assert out["live"] == 2 and out["buckets"]["0-7 days"] == 2 and set(out["by_site"]) == {"BGH", "MRC"}
        with db.session() as s:
            later = quality.study_aging(s, study.pid, date(2099, 1, 1))
        assert later["buckets"]["over 30 days"] == 2

    def test_command_line_phi_exits_three_when_it_finds_something(self, study, capsys):
        assert quality.main(["phi", "--protocol", str(study.pid)]) == 3
        out = capsys.readouterr().out
        assert "3 possible identifier(s)" in out and "617-555-0142" in out

    def test_command_line_aging(self, study, capsys):
        assert quality.main(["aging", "--protocol", str(study.pid), "--today", "2099-01-01"]) == 0
        assert '"over 30 days": 2' in capsys.readouterr().out

    def test_command_line_import_check_uses_the_locked_form_and_registered_patients(self, study, tmp_path, capsys):
        good = tmp_path / "good.csv"
        good.write_text("subject,visit,field,repeat,value\nBGH-001,Week 4,HbA1c,1,6.9\n", encoding="utf-8")
        assert quality.main(["check-import", str(good), "--protocol", str(study.pid)]) == 0
        bad = tmp_path / "bad.csv"
        bad.write_text("subject,visit,field,repeat,value\nZZZ-999,Week 4,HbA1c,1,high\nBGH-001,Week 4,HbA1c,1,99\n",
                       encoding="utf-8")
        assert quality.main(["check-import", str(bad), "--protocol", str(study.pid)]) == 3
        out = capsys.readouterr().out
        assert "unknown subject ZZZ-999" in out and "HbA1c must be a number" in out and "outside 3 to 20" in out
        assert quality.main(["check-import", "--protocol", str(study.pid)]) == 2
