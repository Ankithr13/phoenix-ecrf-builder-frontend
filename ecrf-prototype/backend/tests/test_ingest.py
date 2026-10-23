"""Stage 1: reading the protocol PDF."""

import os

from ecrf.ingest import load, normalise

SAMPLE = os.path.join(os.path.dirname(__file__), "..", "data", "sample", "PHX-401-201_protocol.pdf")


def test_ingest_finds_sections_and_tables():
    doc = load(SAMPLE)
    numbers = {s.number for s in doc.sections}
    assert "7.3.2" in numbers and "6" in numbers
    assert doc.tables, "schedule of activities table should be extracted"
    assert doc.tokens_estimate > 500


def test_normalise_straightens_quotes_and_dashes():
    assert normalise("\u201crest\u201d \u2013 5 min") == '"rest" - 5 min'
