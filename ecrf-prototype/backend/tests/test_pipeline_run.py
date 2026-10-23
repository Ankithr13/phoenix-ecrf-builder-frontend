"""Stages 1 to 3 end to end, plus CDASH enrichment, on the mock backend."""

import os

os.environ["ECRF_BACKEND"] = "mock"

from ecrf import pipeline

SAMPLE = os.path.join(os.path.dirname(__file__), "..", "data", "sample", "PHX-401-201_protocol.pdf")


def test_pipeline_drops_fabricated_field_and_attaches_codes():
    draft = pipeline.run(SAMPLE, protocol_id=1, backend="mock", log=lambda *_: None)
    s = draft.summary
    assert s["rejected"] == 1 and s["approximate"] == 1 and s["flagged"] == 1
    assert draft.rejections[0].name == "Heart Rate"
    w4 = next(f for f in draft.forms if f.visit == "Week 4")
    sys_bp = next(f for f in w4.fields if f.name == "Systolic Blood Pressure")
    assert sys_bp.issue == "conflicting" and sys_bp.cdash == "SYSBP"
