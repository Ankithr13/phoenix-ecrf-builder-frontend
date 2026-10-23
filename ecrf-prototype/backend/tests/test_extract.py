"""Stage 2: the offline mock extractor replays the recorded sample run."""

import os

os.environ["ECRF_BACKEND"] = "mock"

from ecrf.extract import get_extractor
from ecrf.ingest import load

SAMPLE = os.path.join(os.path.dirname(__file__), "..", "data", "sample", "PHX-401-201_protocol.pdf")


def test_mock_lists_sample_visits():
    ex = get_extractor("mock")
    visits = ex.list_visits(load(SAMPLE).text).visits
    assert visits[:2] == ["Screening", "Day 1"] and "Week 12" in visits


def test_mock_returns_nothing_for_other_documents():
    ex = get_extractor("mock")
    assert ex.list_visits("some other protocol").visits == []
