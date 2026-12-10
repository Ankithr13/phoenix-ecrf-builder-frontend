"""Independently computed expected results.

This file imports nothing from the application package. Different code path on
purpose. It reads the tables with raw SQL, works out what a SAP row means from
the stored form JSON itself, and computes with the statistics module,
scipy.stats and collections. Only rows the sponsor has approved count, the same rule the app
applies.

Works on SQLite and Postgres. SQLAlchemy is used only as a database
driver here (plain SQL text, no models), so it shares no logic with the app.

Run directly:  python verification/expected_results.py [protocol_id]
               (reads DATABASE_URL from the environment or the same .env
               files the app uses, so both check the same database)
Imported by:   ecrf/api/dashboard.py, which compares these against the app.
"""

import json
import math
import os
import statistics
import sys
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

from dotenv import load_dotenv
from scipy import stats as scipy_stats
from sqlalchemy import create_engine
from sqlalchemy import text as sql_text

_ENGINES: dict = {}


def _connect(database_url: str):
    for prefix in ("postgres://", "postgresql://"):
        if database_url.startswith(prefix):
            database_url = "postgresql+psycopg://" + database_url[len(prefix):]
    eng = _ENGINES.get(database_url)
    if eng is None:
        # pool_pre_ping: after a Postgres restart, test each pooled
        # connection before use instead of failing the dashboard with a 500.
        # This engine is separate from the app's on purpose (nothing here is
        # shared with ecrf/), so it counts against the database's connection
        # limit too. It reads the same DB_POOL_SIZE / DB_MAX_OVERFLOW settings
        # straight from the environment; the app's defaults are 5 and 5.
        opts = {"pool_pre_ping": True}
        if not database_url.startswith("sqlite"):
            opts["pool_size"] = int(os.getenv("DB_POOL_SIZE", "5"))
            opts["max_overflow"] = int(os.getenv("DB_MAX_OVERFLOW", "5"))
        eng = _ENGINES[database_url] = create_engine(database_url, **opts)
    return eng.connect()


def _placeholders(values, args: dict) -> str:
    """Named placeholders for an IN list, added to args."""
    names = []
    for i, v in enumerate(values):
        args[f"s{i}"] = v
        names.append(f":s{i}")
    return ",".join(names)


def _json(value):
    """JSON columns arrive as text from SQLite and decoded from Postgres."""
    if value is None or isinstance(value, (dict, list)):
        return value
    return json.loads(value)


def _approved(con, protocol_id, site_ids):
    # No sites (a monitor not yet assigned any): no rows, without sending
    # "IN ()", which PostgreSQL refuses.
    if site_ids is not None and not site_ids:
        return []
    sql = ("SELECT o.subject_id, o.visit, o.field_name, o.repeat_num, o.value_num, o.value_text "
           "FROM observation o ")
    args = {"pid": protocol_id}
    where = "WHERE o.protocol_id = :pid AND o.status = 'approved'"
    if site_ids is not None:
        sql += "JOIN subject su ON su.id = o.subject_ref "
        where += f" AND su.site_org_id IN ({_placeholders(site_ids, args)})"
    return [tuple(r) for r in con.execute(sql_text(sql + where), args).fetchall()]


def _subject_count(con, protocol_id, site_ids) -> int:
    if site_ids is not None and not site_ids:
        return 0
    sql = "SELECT COUNT(*) FROM subject WHERE protocol_id = :pid"
    args = {"pid": protocol_id}
    if site_ids is not None:
        sql += f" AND site_org_id IN ({_placeholders(site_ids, args)})"
    return con.execute(sql_text(sql), args).fetchone()[0]


def _locked_form(con, protocol_id):
    row = con.execute(sql_text("SELECT content FROM ecrf_version WHERE protocol_id = :pid AND state = 'locked' "
                           "ORDER BY version DESC LIMIT 1"), {"pid": protocol_id}).fetchone()
    return _json(row[0]) if row else None


def _subject_visit_means(rows, field):
    """subject -> visit -> mean of that visit's readings."""
    acc = defaultdict(lambda: defaultdict(list))
    for subject, visit, name, _repeat, num, _text in rows:
        if name == field and num is not None:
            acc[subject][visit].append(num)
    return {subj: {v: sum(xs) / len(xs) for v, xs in visits.items()} for subj, visits in acc.items()}


def _block(values):
    if not values:
        return None
    return {"n": len(values), "mean": statistics.mean(values),
            "sd": statistics.stdev(values) if len(values) > 1 else None,
            "median": statistics.median(values), "min": min(values), "max": max(values)}


def _descriptive(means, baseline, analysis):
    b = _block([v[baseline] for v in means.values() if baseline in v]) if baseline else None
    a = _block([v[analysis] for v in means.values() if analysis in v]) if analysis else None
    return {"baseline": b, "analysis": a} if (b or a) else None


def _paired(means, baseline, analysis):
    return [(v[baseline], v[analysis]) for v in means.values() if baseline in v and analysis in v]


def _change(means, baseline, analysis):
    pairs = _paired(means, baseline, analysis)
    n = len(pairs)
    if n < 2:
        return None
    diffs = [e - b for b, e in pairs]
    mean = statistics.mean(diffs)
    sd = statistics.stdev(diffs)
    if sd == 0:
        return {"n": n, "mean": mean, "sd": 0.0, "ci_low": mean, "ci_high": mean, "t": None, "p": None}
    se = sd / math.sqrt(n)
    margin = float(scipy_stats.t.ppf(0.975, n - 1)) * se
    t = mean / se
    return {"n": n, "mean": mean, "sd": sd, "ci_low": mean - margin, "ci_high": mean + margin,
            "t": t, "p": 2 * float(scipy_stats.t.sf(abs(t), n - 1))}


def _meets(x, op, threshold):
    if op == "<":
        return x < threshold
    if op == "<=":
        return x <= threshold
    if op == ">":
        return x > threshold
    if op == ">=":
        return x >= threshold
    raise ValueError(op)


def _responders(means, baseline, analysis, rule):
    pairs = _paired(means, baseline, analysis)
    if not pairs:
        return None
    k = 0
    for b, e in pairs:
        if _meets(e - b if rule["on"] == "change" else e, rule["op"], rule["value"]):
            k += 1
    ci = scipy_stats.binomtest(k, len(pairs)).proportion_ci(0.95, method="wilson")
    return {"responders": k, "n": len(pairs), "rate": k / len(pairs), "ci_low": ci.low, "ci_high": ci.high}


def _parse(text):
    try:
        return date.fromisoformat(str(text))
    except ValueError:
        return None


def _teae(rows, field, date_field, baseline):
    # With a baseline visit, only a date at that visit starts treatment: a
    # subject without one is left out, not given an earlier visit instead.
    started, events = {}, defaultdict(list)
    for subject, visit, name, _repeat, _num, text in rows:
        day = _parse(text)
        if day is None:
            continue
        if name == date_field and (not baseline or visit == baseline):
            started[subject] = min(started.get(subject, day), day)
        if name == field:
            events[subject].append(day)
    if not started:
        return None
    count = 0
    for subject, begin in started.items():
        if any(day >= begin for day in events.get(subject, [])):
            count += 1
    return {"subjects": count, "denominator": len(started), "percent": 100.0 * count / len(started)}


def _frequency(rows, field, visit, subjects):
    first = {}
    for subject, seen, name, repeat, _num, text in rows:
        if name == field and seen == visit and text is not None and (subject not in first or repeat < first[subject][0]):
            first[subject] = (repeat, text)
    if not first:
        return None
    tally = Counter(text for _, text in first.values())
    n = sum(tally.values())
    return {"n": n, "missing": max(subjects - n, 0),
            "categories": {k: {"count": c, "percent": c * 100.0 / n} for k, c in tally.items()}}


def _missing(rows, field, slots, subjects):
    expected = subjects * sum(slots.values())
    if not expected:
        return None
    present = set()
    for subject, visit, name, repeat, num, text in rows:
        if name == field and visit in slots and repeat <= slots[visit] and (num is not None or text is not None):
            present.add((subject, visit, repeat))
    return {"percent": 100.0 * (expected - len(present)) / expected, "expected": expected, "present": len(present)}


_ITEM_COLUMNS = "id, kind, field_id, baseline_visit_id, analysis_visit_id, responder_rule"


def item_results(database_url: str, protocol_id: int, item_id: int, site_ids=None) -> dict:
    """Every calculation that applies to one SAP row, or {} if it cannot run."""
    con = _connect(database_url)
    try:
        found = con.execute(sql_text(f"SELECT {_ITEM_COLUMNS} FROM sap_item WHERE id = :item AND protocol_id = :pid"),
                            {"item": item_id, "pid": protocol_id}).fetchone()
        form = _locked_form(con, protocol_id)
        if found is None or form is None:
            return {}
        rows = _approved(con, protocol_id, site_ids)
        subjects = _subject_count(con, protocol_id, site_ids)
    finally:
        con.close()
    return _item(found, form, rows, subjects)


def protocol_results(database_url: str, protocol_id: int, site_ids=None) -> dict:
    """item_results for every SAP row of a protocol: {item id: results}.

    The approved rows, the locked form and the subject count are read once
    and every row is computed from them, so a dashboard with many rows does
    not read the same data once per row. The numbers are the ones
    item_results gives for each row on its own."""
    con = _connect(database_url)
    try:
        items = con.execute(sql_text(f"SELECT {_ITEM_COLUMNS} FROM sap_item WHERE protocol_id = :pid ORDER BY id"),
                            {"pid": protocol_id}).fetchall()
        form = _locked_form(con, protocol_id)
        if not items or form is None:
            return {}
        rows = _approved(con, protocol_id, site_ids)
        subjects = _subject_count(con, protocol_id, site_ids)
    finally:
        con.close()
    return {found[0]: _item(found, form, rows, subjects) for found in items}


def _item(found, form, rows, subjects) -> dict:
    """One SAP row's results from data already read."""
    _, kind, field_id, baseline, analysis, rule_json = found
    rule = _json(rule_json) if rule_json else None

    field, date_field, field_type = None, None, None
    per_visit = {}
    all_fields = [(f["visit"], x) for f in form["forms"] for x in f["fields"]]
    for _, x in all_fields:
        if x.get("field_id") == field_id:
            field, field_type = x["name"], x["type"]
        if x.get("cdash") == "SVSTDTC" and date_field is None:
            date_field = x["name"]
    if field is None:
        return {}
    for visit, x in all_fields:
        if x["name"] == field and x.get("collected", True):
            per_visit[visit] = x.get("repeats", 1)
    slots = per_visit if kind == "safety" else {v: n for v, n in per_visit.items() if v in (baseline, analysis)}

    means = _subject_visit_means(rows, field)
    out = {"percent_missing": _missing(rows, field, slots, subjects)}
    numeric = field_type in ("integer", "decimal")
    if kind in ("endpoint", "baseline", "disposition") and numeric:
        out["descriptive"] = _descriptive(means, baseline, analysis)
    if kind in ("baseline", "disposition") and field_type in ("choice", "boolean", "text"):
        out["frequency"] = _frequency(rows, field, baseline if kind == "baseline" else analysis, subjects)
    if kind == "endpoint":
        out["change_from_baseline"] = _change(means, baseline, analysis)
        if rule:
            out["responder_rate"] = _responders(means, baseline, analysis, rule)
    if kind == "safety":
        out["teae_count"] = _teae(rows, field, date_field, baseline)
    return out


if __name__ == "__main__":
    pid = int(sys.argv[1]) if len(sys.argv) > 1 else 1
    backend = Path(__file__).resolve().parent.parent
    # Same .env files, in the same order, as ecrf/config.py, read here
    # directly so this script still imports nothing from ecrf.
    load_dotenv(backend / ".env")
    load_dotenv(backend.parent / ".env")
    url = os.getenv("DATABASE_URL", f"sqlite:///{backend / 'ecrf.db'}")
    with _connect(url) as connection:
        items = connection.execute(sql_text("SELECT id, label FROM sap_item WHERE protocol_id = :pid"),
                                   {"pid": pid}).fetchall()
    for item, label in items:
        print(label, json.dumps(item_results(url, pid, item), indent=2))
