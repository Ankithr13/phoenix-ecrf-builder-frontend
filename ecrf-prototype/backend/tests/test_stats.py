"""Approved statistics agree with the independent recomputation."""

import sys
from pathlib import Path

# verification/ is deliberately not part of the ecrf package.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from ecrf.stats import registry, seed
from ecrf.storage.models import Base, Observation, Organisation, Protocol
from verification import expected_results as independent


def _frame(rows):
    return pd.DataFrame([{
        "subject_id": r.subject_id, "visit": r.visit, "field_name": r.field_name,
        "repeat_num": r.repeat_num, "value_num": r.value_num, "value_text": r.value_text,
    } for r in rows])


def test_app_and_independent_results_agree(tmp_path):
    url = f"sqlite:///{tmp_path / 'stats.db'}"
    engine = create_engine(url)
    Base.metadata.create_all(engine)
    with Session(engine) as s:
        sponsor = Organisation(name="Sponsor", type="sponsor", code="SPN")
        sites = [Organisation(name="Site A", type="site", code="AAA"),
                 Organisation(name="Site B", type="site", code="BBB")]
        s.add_all([sponsor, *sites])
        s.flush()
        s.add(Protocol(id=1, name="stats test", filename="stats.pdf", text_hash="h" * 64,
                       normalised="text", sections=[], pages=1, tokens_estimate=1,
                       uploaded_by="test", org_id=sponsor.id))
        s.flush()
        seed.seed(s, 1, sites, None)
        # Seeded rows arrive submitted and statistics read approved rows only,
        # so approve them, as the data manager would on Data review.
        rows = s.query(Observation).filter_by(protocol_id=1).all()
        for o in rows:
            o.status = "approved"
        s.commit()
        df = registry.load_frame(s, 1)
    assert registry.run("mean_change_systolic", df) == pytest.approx(
        independent.mean_change_systolic(url, 1), abs=0.01)
    assert registry.run("subjects_per_visit", df) == independent.subjects_per_visit(url, 1)
    assert registry.run("percent_missing", df) == pytest.approx(
        independent.percent_missing(url, 1), abs=0.01)
    assert len(_frame(rows)) == len(df)


def test_unapproved_analysis_is_refused():
    with pytest.raises(registry.UnsupportedAnalysis):
        registry.run("breakdown_by_age", pd.DataFrame())
