"""Writes the accuracy scenarios.

    python tests/s11_accuracy/make_cases.py

cases/fields.jsonl    every field of every scenario: the gold form and the
                      "extracted" form made from it
cases/expected.jsonl  per scenario: what was done to the copy, and the
                      counts that must follow

A scenario starts from a gold form. The extracted form is a copy with a
known number of fields removed, invented or altered, plus changes that
must NOT count as errors (a different case, filler words, an equivalent
unit spelling). The expected numbers are that bookkeeping, not the output
of the code under test.
"""

import json
import random
from pathlib import Path

CASES = Path(__file__).parent / "cases"
# name, type, unit, min, max, cdash, choices
POOL = [
    ("Systolic Blood Pressure", "integer", "mmHg", 60, 250, "SYSBP", None),
    ("Diastolic Blood Pressure", "integer", "mmHg", 30, 150, "DIABP", None),
    ("Heart Rate", "integer", "beats/min", 30, 220, "PULSE", None),
    ("Weight", "decimal", "kg", 2, 300, "WEIGHT", None),
    ("Height", "decimal", "cm", 50, 250, "HEIGHT", None),
    ("Temperature", "decimal", "C", 30, 43, "TEMP", None),
    ("Respiratory Rate", "integer", "breaths/min", 4, 60, None, None),
    ("Oxygen Saturation", "integer", "%", 50, 100, None, None),
    ("Haemoglobin", "decimal", "g/dL", 3, 25, "HGB", None),
    ("Serum Creatinine", "decimal", "mg/dL", 0.1, 20, "CREAT", None),
    ("Fasting Plasma Glucose", "decimal", "mmol/L", 1.1, 44.4, "GLUC", None),
    ("HbA1c", "decimal", "%", 3, 20, "HBA1C", None),
    ("ALT", "integer", "U/L", 0, 5000, None, None),
    ("Platelets", "integer", "10^9/L", 1, 2000, None, None),
    ("QTcF Interval", "integer", "ms", 250, 700, None, None),
    ("ECG Result", "choice", None, None, None, "EGINTPR", ["Normal", "Abnormal NCS", "Abnormal CS"]),
    ("Position", "choice", None, None, None, "VSPOS", ["Seated", "Supine", "Standing"]),
    ("AE Severity", "choice", None, None, None, "AESEV", ["Mild", "Moderate", "Severe"]),
    ("Adverse Event Term", "text", None, None, None, "AETERM", None),
    ("AE Start Date", "date", None, None, None, "AESTDTC", None),
    ("Pregnancy Test Result", "choice", None, None, None, None, ["Negative", "Positive"]),
    ("Fasting", "boolean", None, None, None, None, None),
    ("Concomitant Medication Name", "text", None, None, None, None, None),
    ("Six Minute Walk Distance", "integer", "m", 0, 1000, None, None),
]
INVENTED = ["Bone Marrow Cellularity", "Grip Strength", "Retinal Thickness", "CSF Protein", "Sleep Latency",
            "Telemetry Vest Hours", "Stool Calprotectin", "Sweat Chloride", "Tear Film Breakup Time", "Ankle Brachial Index"]
VISITS = ["Screening", "Day 1", "Week 4", "Week 8", "Week 12", "Follow-up"]
HARMLESS = {"upper": lambda n: n.upper(), "filler": lambda n: f"{n} Result" if not n.endswith("Result") else n.lower(),
            "punctuation": lambda n: n.replace(" ", "-"), "spaces": lambda n: f"  {n} "}
SAME_UNIT = {"beats/min": "bpm", "mmHg": "mm Hg", "C": "°C", "%": "percent", "ms": "msec"}
WRONG = {"unit": lambda f: {**f, "unit": "furlongs"}, "min": lambda f: {**f, "min": (f["min"] or 0) + 7},
         "max": lambda f: {**f, "max": (f["max"] or 100) - 3}, "type": lambda f: {**f, "type": "boolean" if f["type"] == "text" else "text"},
         "required": lambda f: {**f, "required": not f.get("required", True)},
         "repeats": lambda f: {**f, "repeats": f.get("repeats", 1) + 2},
         "choices": lambda f: {**f, "choices": ["Yes", "No"]}}


def field(row, **extra) -> dict:
    name, kind, unit, lo, hi, cdash, choices = row
    return {"name": name, "type": kind, "unit": unit, "min": lo, "max": hi, "cdash": cdash, "choices": choices,
            "required": True, "repeats": 1, **extra}


def scenario(index: int) -> tuple[list[dict], dict]:
    rng = random.Random(1100 + index)
    name = f"s{index:02d}"
    visits = VISITS[: rng.randint(1, len(VISITS))]
    n_missed, n_invented, n_wrong = (rng.choice([0, 0, 1, 2, 4]) for _ in range(3))
    perfect = index % 7 == 0
    if perfect:
        n_missed = n_invented = n_wrong = 0
    drop_visit = index % 11 == 5 and len(visits) > 2
    extra_visit = index % 13 == 6
    rows, expected = [], {"scenario": name, "visits": visits, "by_visit": {}, "missed": [], "invented": [], "wrong": [],
                          "attributes": {a: {"compared": 0, "correct": 0} for a in WRONG}}
    gold: dict[str, list[dict]] = {v: [field(r) for r in rng.sample(POOL, rng.randint(4, 10))] for v in visits}
    slots = [(v, f["name"]) for v in visits for f in gold[v]]
    dropped_visit = visits[-1] if drop_visit else None
    usable = [s for s in slots if s[0] != dropped_visit]
    missed = set(rng.sample(usable, min(n_missed, max(0, len(usable) - 2))))
    survivors = [s for s in usable if s not in missed]
    wrong_at = dict(zip(rng.sample(survivors, min(n_wrong, len(survivors))),
                        (rng.choice(list(WRONG)) for _ in range(n_wrong)), strict=False))
    totals = {"gold": 0, "extracted": 0, "matched": 0}
    kept_scores = []
    for v in visits:
        e_fields = []
        for f in gold[v]:
            rows.append({"scenario": name, "side": "gold", "visit": v, **f})
            key = (v, f["name"])
            if v == dropped_visit or key in missed:
                expected["missed"].append({"visit": v, "name": f["name"]})
                continue
            out = dict(f)
            attr = wrong_at.get(key)
            if attr and (attr != "choices" or f["type"] == "choice") and (attr not in ("min", "max", "unit") or f["type"] in ("integer", "decimal")):
                out = WRONG[attr](out)
                expected["wrong"].append({"visit": v, "name": f["name"], "attribute": attr})
            else:
                attr = None
            # Changes that are not errors. A field without a code is matched by name, so its name may be respelled.
            if rng.random() < 0.3:
                out["name"] = HARMLESS[rng.choice(list(HARMLESS))](out["name"])
            if out["unit"] in SAME_UNIT and attr != "unit" and rng.random() < 0.5:
                out["unit"] = SAME_UNIT[out["unit"]]
            if out["choices"] and attr != "choices" and rng.random() < 0.5:
                out["choices"] = [c.upper() for c in reversed(out["choices"])]
            out["match_score"] = round(rng.uniform(88, 100), 1)
            kept_scores.append((out["match_score"], True))
            for a in WRONG:
                expected["attributes"][a]["compared"] += 1
                expected["attributes"][a]["correct"] += a != attr
            e_fields.append(out)
        invented_here = []
        if v != dropped_visit:
            for _ in range(n_invented // len(visits) + (1 if visits.index(v) < n_invented % len(visits) else 0)):
                taken = {x["name"] for x in gold[v]} | {x["name"] for x in invented_here}
                pick = next(n for n in rng.sample(INVENTED, len(INVENTED)) if n not in taken)
                made = {"name": pick, "type": "decimal", "unit": None, "min": None, "max": None, "cdash": None,
                        "choices": None, "required": True, "repeats": 1, "match_score": round(rng.uniform(60, 96), 1)}
                invented_here.append(made)
                kept_scores.append((made["match_score"], False))
                expected["invented"].append({"visit": v, "name": pick})
        # A field the run already rejected is on the form but does not count as extracted.
        if rng.random() < 0.3 and v != dropped_visit:
            e_fields.append({**field(("Rejected Field", "text", None, None, None, None, None)), "status": "rejected",
                             "match_score": 41.0})
        for f in [*e_fields, *invented_here]:
            rows.append({"scenario": name, "side": "extracted", "visit": v, **f})
        live = [f for f in [*e_fields, *invented_here] if f.get("status") != "rejected"]
        counts = {"gold": len(gold[v]), "extracted": len(live), "matched": len(live) - len(invented_here)}
        if v == dropped_visit:
            counts = {"gold": len(gold[v]), "extracted": 0, "matched": 0}
        expected["by_visit"][v] = counts
        for k in totals:
            totals[k] += counts[k]
    expected["missing_visits"] = [dropped_visit] if dropped_visit else []
    expected["extra_visits"] = []
    if extra_visit:
        made = {**field(("Unscheduled Finding", "text", None, None, None, None, None)), "match_score": 72.5}
        rows.append({"scenario": name, "side": "extracted", "visit": "Unscheduled", **made})
        expected["extra_visits"] = ["Unscheduled"]
        expected["by_visit"]["Unscheduled"] = {"gold": 0, "extracted": 1, "matched": 0}
        expected["invented"].append({"visit": "Unscheduled", "name": "Unscheduled Finding"})
        totals["extracted"] += 1
        kept_scores.append((72.5, False))
    expected["overall"] = totals
    expected["sweep"] = [{"threshold": t, "extracted": sum(s >= t for s, _ in kept_scores),
                          "matched": sum(s >= t and real for s, real in kept_scores)} for t in (50, 70, 80, 85, 90, 95, 97, 100)]
    return rows, expected


def build(n: int = 90) -> tuple[list[dict], list[dict]]:
    fields, expected = [], []
    for i in range(1, n + 1):
        rows, exp = scenario(i)
        fields += rows
        expected.append(exp)
    return fields, expected


def dumps(rows: list[dict]) -> str:
    return "".join(json.dumps({k: v for k, v in r.items() if v is not None}, ensure_ascii=False, sort_keys=True) + "\n"
                   for r in rows)


def main() -> None:
    CASES.mkdir(exist_ok=True)
    fields, expected = build()
    (CASES / "fields.jsonl").write_text(dumps(fields), encoding="utf-8", newline="\n")
    (CASES / "expected.jsonl").write_text(dumps(expected), encoding="utf-8", newline="\n")
    print(f"{len(expected)} scenarios, {len(fields)} field rows")


if __name__ == "__main__":
    main()
