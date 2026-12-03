"""ecrf.quality against its three case tables."""

import csv
import io
from datetime import date

import pytest
from ecrf_testkit import builders as b
from ecrf_testkit import cases

from ecrf import quality

pytestmark = [pytest.mark.unit, pytest.mark.feature]

IDENTIFIERS = cases.load(__file__, "identifiers.jsonl")
AGING = cases.load(__file__, "aging.jsonl")
IMPORTS = cases.load(__file__, "imports.jsonl")
GEN = cases.generator(__file__)


def test_tables_are_current():
    cases.assert_current(__file__, GEN.TABLES)


@pytest.mark.parametrize("case", IDENTIFIERS, ids=cases.ids(IDENTIFIERS, "note"))
def test_identifiers(case):
    found = quality.scan_text(case["text"])
    assert sorted(f.kind for f in found) == case["expected"]
    for f in found:
        assert case["text"][f.start:f.start + len(f.text)] == f.text, "the position points at the fragment"
    assert [f.start for f in found] == sorted(f.start for f in found)


@pytest.mark.parametrize("case", [c for c in IDENTIFIERS if c["expected"]][::4], ids=lambda c: c["note"][:30])
def test_redaction_removes_every_finding(case):
    cleaned = quality.redact(case["text"])
    assert quality.scan_text(cleaned) == []
    for f in quality.scan_text(case["text"]):
        assert f.text not in cleaned
    assert sorted(set(case["expected"])) == sorted({k for k in quality.PATTERNS if f"[{k}]" in cleaned})


@pytest.mark.parametrize("case", [c for c in IDENTIFIERS if not c["expected"]], ids=lambda c: c["text"][:30] or "blank")
def test_clean_text_is_left_exactly_as_it_was(case):
    assert quality.redact(case["text"]) == case["text"]


@pytest.mark.parametrize("case", AGING, ids=cases.ids(AGING, "note"))
def test_aging(case):
    queries = [{**q, "raised_at": date.fromisoformat(q["raised_at"])} for q in case["queries"]]
    assert quality.aging(queries, date.fromisoformat(case["today"])) == case["expected"]


def form_draft():
    visits = []
    for visit, fields in GEN.FORM.items():
        made = []
        for name, (kind, lo, hi, repeats, required, choices) in fields.items():
            made.append(b.field(name, kind, min=lo, max=hi, repeats=repeats, required=required, choices=choices))
        visits.append(b.visit(visit, made))
    return b.draft(visits)


DRAFT = form_draft()


def as_csv(rows) -> str:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(quality.IMPORT_COLUMNS)
    w.writerows(rows)
    return buf.getvalue()


@pytest.mark.parametrize("case", IMPORTS, ids=cases.ids(IMPORTS, "file"))
def test_import_check(case):
    problems = quality.validate_import(as_csv(case["rows"]), DRAFT, set(GEN.SUBJECTS))
    assert sorted([p.line, p.severity, p.code] for p in problems) == case["expected"]
    summary = quality.summarise(problems)
    assert summary["errors"] == sum(e[1] == "error" for e in case["expected"])
    assert summary["warnings"] == sum(e[1] == "warning" for e in case["expected"])
    assert summary["loadable"] is (summary["errors"] == 0)
    assert sum(summary["by_code"].values()) == len(case["expected"])


def test_the_tables_cover_every_kind_and_code():
    assert {k for c in IDENTIFIERS for k in c["expected"]} == set(quality.PATTERNS)
    assert {e[2] for c in IMPORTS for e in c["expected"]} == {"format", "range", "visit", "field", "repeat", "duplicate",
                                                             "subject", "missing", "identifier"}
    assert any(not c["expected"] for c in IMPORTS), "some files are clean"
    assert {name for c in AGING for name, n in c["expected"]["buckets"].items() if n} == {n for n, _, _ in quality.AGE_BUCKETS}
