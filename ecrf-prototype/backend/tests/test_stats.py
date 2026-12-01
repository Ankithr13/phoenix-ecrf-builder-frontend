"""Approved statistics agree with the independent recomputation.

The statistics are run per row of the analysis plan (SAP), so this seeds the
synthetic data, approves it, adds one endpoint row and compares every result
the dashboard reports with verification/expected_results.py.
"""

import pandas as pd
import pytest
from sqlalchemy import select
from test_lock_sites_data import lock_and_assign, sponsor_draft

from ecrf.stats import registry
from ecrf.storage import db
from ecrf.storage.models import Observation

SBP = "Systolic Blood Pressure"


def test_app_and_independent_results_agree(client, demo_accounts):
    pid = sponsor_draft()
    dm = lock_and_assign(pid, "BGH", "MRC")
    assert dm.post(f"/api/data/seed/{pid}").json()["seeded"] > 0
    # Seeded rows arrive submitted; statistics read approved rows only.
    with db.session() as s:
        for o in s.scalars(select(Observation).where(Observation.protocol_id == pid)):
            o.status = "approved"
    forms = dm.get(f"/api/protocols/{pid}/draft").json()["draft"]["forms"]
    field_id = next(f["field_id"] for form in forms if form["visit"] == "Day 1"
                    for f in form["fields"] if f["name"] == SBP)
    r = dm.post(f"/api/protocols/{pid}/sap", json={
        "label": "Change in SBP", "endpoint_concept": "Systolic blood pressure",
        "kind": "endpoint", "field_id": field_id,
        "baseline_visit_id": "Day 1", "analysis_visit_id": "Week 12"})
    assert r.status_code == 200, r.text

    stats = dm.get(f"/api/dashboard/{pid}").json()["stats"]
    assert {"descriptive", "change_from_baseline", "percent_missing"} <= {s["name"] for s in stats}
    assert all(s["pass"] for s in stats), stats


def test_unapproved_analysis_is_refused():
    with pytest.raises(registry.UnsupportedAnalysis):
        registry.run("breakdown_by_age", pd.DataFrame(), None)
