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
from ecrf.storage.models import Base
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
    rows = seed.generate(protocol_id=1)
    with Session(engine) as s:
        s.add_all(rows)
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
