"""Stage 3: the grounding check scores quotes against the protocol."""

import os

from ecrf.ingest import load
from ecrf.verify import locate

SAMPLE = os.path.join(os.path.dirname(__file__), "..", "data", "sample", "PHX-401-201_protocol.pdf")


def test_exact_and_fuzzy_and_rejected():
    doc = load(SAMPLE)
    assert locate("Systolic values outside 60 to 250 mmHg", doc.text)[0] == "exact"
    v, score, _ = locate("rested in the seated position for five minutes", doc.text)
    assert v == "approximate" and score >= 90
    v, score, _ = locate("heart rate will be recorded at each visit alongside blood pressure", doc.text)
    assert score < 90
