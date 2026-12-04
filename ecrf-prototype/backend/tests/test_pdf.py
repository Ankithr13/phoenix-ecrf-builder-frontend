"""Pagination of the printable blank eCRF."""

import re
from io import BytesIO

import pdfplumber

from ecrf.pdf import blank_ecrf
from ecrf.schema import DraftECRF, FieldDef, Source, VisitForm


def _number(name: str, repeats: int = 1) -> FieldDef:
    return FieldDef(
        name=name,
        type="decimal",
        repeats=repeats,
        unit="mmHg",
        source=Source(section="Assessments", quote="Record the measurements."),
    )


def _render(*forms: VisitForm) -> bytes:
    draft = DraftECRF(protocol_id=1, protocol_hash="test", backend="test", model="test", forms=list(forms))
    return blank_ecrf("Pagination test", 1, "2026-12-03", draft)


def _pages(pdf: bytes) -> list[str]:
    with pdfplumber.open(BytesIO(pdf)) as document:
        return [page.extract_text() or "" for page in document.pages]


def test_repeated_readings_can_span_pages_and_finish_with_signature():
    for count in (36, 48):
        pages = _pages(_render(VisitForm(visit="Baseline", fields=[_number("Blood pressure", count)])))
        assert [int(n) for page in pages for n in re.findall(r"\bReading (\d+)\b", page)] == list(range(1, count + 1))
        assert sum("Investigator signature" in page for page in pages) == 1
        assert f"Reading {count}" in pages[-1]
        assert "Completed by" in pages[-1] and "Investigator signature" in pages[-1]
        if count == 48:
            assert len(pages) >= 3


def test_each_visit_page_repeats_identifiers_for_the_correct_visit():
    baseline = VisitForm(visit="Baseline", fields=[_number(f"Measurement {n}") for n in range(1, 31)])
    followup = VisitForm(visit="Follow-up", fields=[_number("Final measurement")])
    pages = _pages(_render(baseline, followup))

    assert len(pages) >= 4
    assert "Patient code" not in pages[0]
    for page in pages[1:-1]:
        assert page.splitlines()[1] == "Baseline"
        assert "Site" in page and "Patient code" in page
    assert "Measurement 30" in pages[-2] and "Investigator signature" in pages[-2]
    assert pages[-1].splitlines()[1] == "Follow-up"
    assert "Site" in pages[-1] and "Patient code" in pages[-1]
    assert "Final measurement" in pages[-1] and "Investigator signature" in pages[-1]
