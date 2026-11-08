"""Independently computed expected results.

This file imports nothing from the application package. Different code path on purpose. Reads
the observation table with raw SQL and computes by hand. Only rows the
sponsor has approved count, the same rule the app applies.

Works on SQLite and Postgres. SQLAlchemy is used only as a database
driver here (plain SQL text, no models), so it shares no logic with the app.

Run directly:  python verification/expected_results.py [protocol_id]
               (reads DATABASE_URL from the environment or the same .env
               files the app uses, so both check the same database)
Imported by:   ecrf/api/dashboard.py, which compares these against the app.
"""

import os
import sys
from collections import defaultdict
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine, text

_ENGINES: dict = {}


def _rows(database_url: str, sql: str, protocol_id: int) -> list:
    for prefix in ("postgres://", "postgresql://"):
        if database_url.startswith(prefix):
            database_url = "postgresql+psycopg://" + database_url[len(prefix):]
    eng = _ENGINES.get(database_url)
    if eng is None:
        # pool_pre_ping: after a Postgres restart, test each pooled
        # connection before use instead of failing the dashboard with a 500.
        eng = _ENGINES[database_url] = create_engine(database_url, pool_pre_ping=True)
    with eng.connect() as con:
        return [tuple(r) for r in con.execute(text(sql), {"pid": protocol_id})]


def mean_change_systolic(database_url: str, protocol_id: int) -> float:
    rows = _rows(
        database_url,
        "SELECT subject_id, visit, value_num FROM observation "
        "WHERE protocol_id = :pid AND status = 'approved' "
        "AND field_name = 'Systolic Blood Pressure' AND value_num IS NOT NULL",
        protocol_id,
    )

    # subject -> visit -> list of readings
    acc: dict[str, dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
    for subj, visit, val in rows:
        acc[subj][visit].append(val)

    diffs = []
    for visits in acc.values():
        if "Day 1" in visits and "Week 12" in visits:
            b = sum(visits["Day 1"]) / len(visits["Day 1"])
            e = sum(visits["Week 12"]) / len(visits["Week 12"])
            diffs.append(e - b)
    # Subjects with no Week 12 are simply not in diffs. That is the rule.
    return sum(diffs) / len(diffs) if diffs else float("nan")


def subjects_per_visit(database_url: str, protocol_id: int) -> dict[str, int]:
    rows = _rows(
        database_url,
        "SELECT visit, COUNT(DISTINCT subject_id) FROM observation "
        "WHERE protocol_id = :pid AND status = 'approved' GROUP BY visit",
        protocol_id,
    )
    return {v: int(n) for v, n in rows}


def percent_missing(database_url: str, protocol_id: int) -> float:
    rows = _rows(
        database_url,
        "SELECT DISTINCT subject_id, visit, field_name FROM observation "
        "WHERE protocol_id = :pid AND status = 'approved' "
        "AND (value_num IS NOT NULL OR value_text IS NOT NULL)",
        protocol_id,
    )
    subjects = {r[0] for r in rows}
    fields_by_visit: dict[str, set] = defaultdict(set)
    for _, v, f in rows:
        fields_by_visit[v].add(f)
    expected = sum(len(fs) for fs in fields_by_visit.values()) * len(subjects)
    present = len(rows)
    return round(100.0 * (expected - present) / expected, 1) if expected else 0.0


if __name__ == "__main__":
    pid = int(sys.argv[1]) if len(sys.argv) > 1 else 1
    backend = Path(__file__).resolve().parent.parent
    # Same .env files, in the same order, as ecrf/config.py, read here
    # directly so this script still imports nothing from ecrf.
    load_dotenv(backend / ".env")
    load_dotenv(backend.parent / ".env")
    default = f"sqlite:///{backend / 'ecrf.db'}"
    url = os.getenv("DATABASE_URL", default)
    print("mean_change_systolic", round(mean_change_systolic(url, pid), 3))
    print("subjects_per_visit  ", subjects_per_visit(url, pid))
    print("percent_missing     ", percent_missing(url, pid))
