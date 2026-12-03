"""Writes the golden datasets and their expected statistics.

    python tests/s10_statistics/make_cases.py

cases/datasets/dNN.csv  synthetic approved values, in the columns the
                        statistics read (registry.COLUMNS)
cases/expected.jsonl    one analysis per line with its expected result,
                        computed by reference.py

Each dataset has a purpose, named in its `story`: dropouts, a single
subject, identical changes, repeats to average, missing readings, and so on.
"""

import csv
import datetime
import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))

import reference  # noqa: E402

CASES = HERE / "cases"
COLUMNS = ["subject_id", "visit", "field_name", "repeat_num", "value_num", "value_text"]
BASE, END = "Screening", "Week 12"
SBP, AE, VDATE, SEV = "Systolic Blood Pressure", "AE Start Date", "Visit date", "AE Severity"

STORIES = [
    ("everyone completes", {"n": 12, "dropout": 0.0, "repeats": 3}),
    ("one in four drops out before the analysis visit", {"n": 16, "dropout": 0.25, "repeats": 3}),
    ("half drop out", {"n": 10, "dropout": 0.5, "repeats": 1}),
    ("a single subject", {"n": 1, "dropout": 0.0, "repeats": 3}),
    ("two subjects, the fewest a paired test accepts", {"n": 2, "dropout": 0.0, "repeats": 1}),
    ("every subject changes by exactly the same amount", {"n": 8, "dropout": 0.0, "repeats": 1, "same_change": -10}),
    ("nobody changes at all", {"n": 6, "dropout": 0.0, "repeats": 2, "same_change": 0}),
    ("some readings of the triplicate are missing", {"n": 14, "dropout": 0.1, "repeats": 3, "missing_reading": 0.3}),
    ("a large study", {"n": 60, "dropout": 0.15, "repeats": 3}),
    ("subjects with an analysis value but no baseline", {"n": 12, "dropout": 0.0, "repeats": 1, "no_baseline": 0.3}),
    ("values with decimals", {"n": 15, "dropout": 0.1, "repeats": 2, "decimals": True}),
    ("a large effect with little spread", {"n": 20, "dropout": 0.0, "repeats": 1, "effect": -30, "spread": 2}),
    ("no effect and wide spread", {"n": 20, "dropout": 0.0, "repeats": 1, "effect": 0, "spread": 25}),
    ("values increase", {"n": 18, "dropout": 0.2, "repeats": 2, "effect": 12}),
    ("nobody has data at the analysis visit", {"n": 7, "dropout": 1.0, "repeats": 1}),
    ("nobody has any data", {"n": 0, "dropout": 0.0, "repeats": 1}),
]
VARIANTS = 3
RULES = [{"on": "change", "op": "<=", "value": -10}, {"on": "change", "op": "<", "value": 0},
         {"on": "value", "op": "<", "value": 140}, {"on": "value", "op": ">=", "value": 130},
         {"on": "change", "op": ">", "value": 5}]


def dataset(index: int, story: str, n, dropout, repeats, same_change=None, missing_reading=0.0, no_baseline=0.0,
            decimals=False, effect=-8, spread=10) -> tuple[list[dict], int]:
    rng = random.Random(1000 + index)
    registered = n + rng.randint(0, 3)      # some registered subjects have no data at all
    rows = []

    def add(subject, visit, field, repeat, num=None, text=None):
        rows.append({"subject_id": subject, "visit": visit, "field_name": field, "repeat_num": repeat,
                     "value_num": num, "value_text": text})

    def reading(centre):
        v = centre + rng.uniform(-3, 3)
        return round(v, 1) if decimals else float(round(v))

    day0 = datetime.date(2026, 1, 5)
    for i in range(1, n + 1):
        subject = f"S-{i:03d}"
        base = rng.gauss(150, 12)
        has_baseline = rng.random() >= no_baseline
        completes = rng.random() >= dropout
        if has_baseline:
            add(subject, BASE, VDATE, 1, text=(day0 + datetime.timedelta(days=i)).isoformat())
            for r in range(1, repeats + 1):
                if rng.random() >= missing_reading:
                    add(subject, BASE, SBP, r, num=reading(base) if same_change is None else float(round(base)))
            add(subject, BASE, "Position", 1, text=rng.choice(["Seated", "Seated", "Supine"]))
        if completes:
            change = same_change if same_change is not None else rng.gauss(effect, spread)
            add(subject, END, VDATE, 1, text=(day0 + datetime.timedelta(days=84 + i)).isoformat())
            for r in range(1, repeats + 1):
                if rng.random() >= missing_reading:
                    add(subject, END, SBP, r,
                        num=reading(base + change) if same_change is None else float(round(base) + same_change))
            add(subject, END, "Position", 1, text=rng.choice(["Seated", "Supine", "Standing"]))
            if rng.random() < 0.2:
                add(subject, END, "Position", 2, text="Supine")
        if rng.random() < 0.4:
            offset = rng.choice([-20, -1, 0, 1, 30, 90])
            add(subject, "Day 1", AE, 1, text=(day0 + datetime.timedelta(days=i + offset)).isoformat())
            add(subject, "Day 1", SEV, 1, text=rng.choice(["Mild", "Moderate", "Severe"]))
        if rng.random() < 0.05:
            add(subject, "Day 1", AE, 1, text="not a date")
    return rows, registered


def clean(value):
    """NaN has no place in JSON; a result that is not a number is null."""
    if isinstance(value, float) and value != value:
        return None
    if isinstance(value, dict):
        return {k: clean(v) for k, v in value.items()}
    return value


def build() -> tuple[dict[str, list[dict]], list[dict]]:
    datasets, expected = {}, []
    # Each story three times over with different random patients, so a result
    # that only holds for one lucky draw does not pass.
    variants = [(story, kw, v) for v in range(VARIANTS) for story, kw in STORIES]
    for index, (story, kw, _variant) in enumerate(variants, 1):
        name = f"d{index:02d}"
        rows, registered = dataset(index, story, **kw)
        datasets[name] = rows
        repeats = kw["repeats"]

        def line(calc, result, name=name, story=story, registered=registered, **params):
            expected.append({"dataset": name, "story": story, "subjects": registered, "calculation": calc,
                             "params": params, "expected": clean(result)})

        line("descriptive", reference.descriptive(rows, SBP, BASE, END), baseline=BASE, analysis=END)
        line("descriptive", reference.descriptive(rows, SBP, BASE, None), baseline=BASE, analysis=None)
        line("descriptive", reference.descriptive(rows, SBP, None, END), baseline=None, analysis=END)
        line("change_from_baseline", reference.change_from_baseline(rows, SBP, BASE, END), baseline=BASE, analysis=END)
        for rule in RULES:
            line("responder_rate", reference.responder_rate(rows, SBP, BASE, END, rule), baseline=BASE, analysis=END,
                 rule=rule)
        line("frequency", reference.frequency(rows, "Position", END, registered), kind="endpoint", analysis=END)
        line("frequency", reference.frequency(rows, "Position", BASE, registered), kind="baseline", baseline=BASE)
        line("frequency", reference.frequency(rows, SEV, "Day 1", registered), kind="safety", analysis="Day 1",
             field=SEV)
        for slots in ({BASE: repeats, END: repeats}, {END: repeats}, {BASE: 1}):
            line("percent_missing", reference.percent_missing(rows, SBP, slots, registered), slots=slots)
        line("teae_count", reference.teae_count(rows, AE, VDATE, None), baseline=None)
        line("teae_count", reference.teae_count(rows, AE, VDATE, BASE), baseline=BASE)
        line("teae_count", reference.teae_count(rows, AE, VDATE, END), baseline=END)
    return datasets, expected


def main() -> None:
    datasets, expected = build()
    (CASES / "datasets").mkdir(parents=True, exist_ok=True)
    total = 0
    for name, rows in datasets.items():
        with open(CASES / "datasets" / f"{name}.csv", "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=COLUMNS, lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
        total += len(rows)
    with open(CASES / "expected.jsonl", "w", encoding="utf-8", newline="\n") as f:
        for row in expected:
            f.write(json.dumps(row, sort_keys=True) + "\n")
    print(f"{len(datasets)} datasets, {total} rows; {len(expected)} expected results")


if __name__ == "__main__":
    main()
