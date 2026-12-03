"""Writes the case tables for ecrf.quality.

    python tests/s13_data_quality/make_cases.py

identifiers.jsonl  free text with identifiers planted in it (or none), and
                   which kinds a scan must report
aging.jsonl        sets of queries and a date, and the bucket counts
imports.jsonl      CSV files with problems planted on known lines

Every expected value is known from how the case was put together. All
names, numbers and addresses are invented; none belongs to a person.
"""

import datetime
import json
import random
from pathlib import Path

CASES = Path(__file__).parent / "cases"

CLEAN = [
    "Patient reports mild headache since the last visit.", "BP 128/82 after five minutes seated.",
    "Dose reduced to 500 mg on 2026-02-14 per protocol section 6.3.", "Visit performed within window, Week 4 day 28.",
    "Sample haemolysed; redraw scheduled.", "Subject BGH-001 withdrew consent at Week 8.",
    "ECG repeated x3, QTcF 431 ms, reviewed by Dr Okafor.", "No concomitant medication changes.",
    "Nausea grade 1, resolved without treatment in 2 days.", "Fasting 10 hours confirmed.",
    "Weight 70.5 kg, height 175 cm, BMI 23.0.", "Lab kit 4471-B used, courier ref 99812.",
    "Ratio 1-2-3 dilution, lot 2024-11-07.", "Called site pharmacy ext 2241 about resupply.",
    "Born preterm noted in history, no dates recorded.", "Lives alone, drives to the clinic.",
    "HbA1c 7.2 % at Screening and 6.8 % at Week 12.", "Protocol deviation PD-0042 filed.",
    "Follow-up at 10:30, room 214.", "Version 3.2 of the consent form signed.",
]
PLANTS = {
    "email": ["jordan.avery@example.org", "pat_lee99@mail.example.com", "r.okoye+trial@clinic.example.net"],
    "phone": ["617-555-0142", "(415) 555-0199", "+1 212 555 0175", "020.555.0113", "+44 161 555 0188"],
    "national_id": ["078-05-1120", "219-09-9999", "457-55-5462"],
    "record_number": ["MRN 00482913", "MRN: A-558210", "medical record number 7741209", "Hospital No. 5520187",
                      "NHS number 9434765919"],
    "date_of_birth": ["DOB 14/03/1961", "DOB: 1958-11-02", "date of birth 7 June 1949", "born on 23-09-1972",
                      "d.o.b. 01.02.1980"],
    "titled_name": ["Mr Alan Whitfield", "Mrs. Okonkwo", "Ms Priya Raman", "Miss Hartley", "Mx Rowan Ellis"],
    "address": ["42 Maple Street", "1180 Harbor View Road", "7 Elm Ave", "305 Kings Court", "19 Station Lane"],
}
JOINS = ["{clean} Contact: {plant}.", "{plant} - {clean}", "{clean} ({plant})", "Per {plant}, {clean_lower}",
         "{clean}\n{plant}"]


def identifier_cases() -> list[dict]:
    rng = random.Random(1300)
    rows = [{"text": c, "expected": [], "note": "ordinary clinical note"} for c in CLEAN]
    rows += [{"text": "", "expected": [], "note": "empty"}, {"text": "   ", "expected": [], "note": "blank"}]
    for kind, plants in PLANTS.items():
        for plant in plants:
            rows.append({"text": plant, "expected": [kind], "note": "the identifier alone"})
            for clean in rng.sample(CLEAN, 6):
                join = rng.choice(JOINS)
                text = join.format(clean=clean, plant=plant, clean_lower=clean[0].lower() + clean[1:])
                rows.append({"text": text, "expected": [kind], "note": f"{kind} in a note"})
    kinds = list(PLANTS)
    for _ in range(700):
        chosen = rng.sample(kinds, rng.choice([2, 2, 3, 4]))
        parts = [rng.choice(CLEAN)]
        for k in chosen:
            parts += [rng.choice(PLANTS[k]) + ".", rng.choice(CLEAN)]
        rows.append({"text": " ".join(parts), "expected": sorted(chosen), "note": "several kinds in one note"})
    for kind, plants in PLANTS.items():
        for plant in plants:
            rows.append({"text": f"{plant} and again {plant}", "expected": [kind, kind], "note": "the same identifier twice"})
    return rows


# ------------------------------------------------------------------ aging

def aging_cases() -> list[dict]:
    rng = random.Random(1301)
    rows = []
    today = datetime.date(2026, 6, 15)

    def expected(queries):
        names = ["0-7 days", "8-14 days", "15-30 days", "over 30 days"]
        buckets = dict.fromkeys(names, 0)
        by_site, oldest, live = {}, None, 0
        for q in queries:
            if q["status"] not in ("open", "answered"):
                continue
            days = max((today - datetime.date.fromisoformat(q["raised_at"])).days, 0)
            name = names[0] if days <= 7 else names[1] if days <= 14 else names[2] if days <= 30 else names[3]
            buckets[name] += 1
            live += 1
            site = q["site"] or "unassigned"
            by_site.setdefault(site, dict.fromkeys(names, 0))[name] += 1
            oldest = days if oldest is None else max(oldest, days)
        return {"live": live, "buckets": buckets, "by_site": dict(sorted(by_site.items())), "oldest_days": oldest}

    def add(queries, note):
        rows.append({"today": today.isoformat(), "queries": queries, "expected": expected(queries), "note": note})

    add([], "no queries")
    for days in [0, 1, 6, 7, 8, 13, 14, 15, 29, 30, 31, 32, 90, 365, -1, -10]:
        raised = (today - datetime.timedelta(days=days)).isoformat()
        for status in ["open", "answered", "closed", "cancelled"]:
            add([{"status": status, "raised_at": raised, "site": "BGH"}], f"one {status} query, {days} days old")
    for _ in range(330):
        queries = [{"status": rng.choice(["open", "open", "answered", "closed", "cancelled"]),
                    "raised_at": (today - datetime.timedelta(days=rng.choice([0, 3, 7, 8, 14, 15, 22, 30, 31, 60, 200]))).isoformat(),
                    "site": rng.choice(["BGH", "MRC", None])} for _ in range(rng.randint(1, 12))]
        add(queries, "a mix")
    return rows


# ---------------------------------------------------------------- imports

# visit -> name -> (type, min, max, repeats, required, choices)
FORM = {
    "Screening": {"Systolic Blood Pressure": ("integer", 60, 250, 3, True, None), "Weight": ("decimal", 2, 300, 1, True, None),
                  "Position": ("choice", None, None, 1, True, ["Seated", "Supine"]),
                  "Visit date": ("date", None, None, 1, True, None), "Fasting": ("boolean", None, None, 1, True, None),
                  "Comments": ("text", None, None, 1, False, None)},
    "Week 4": {"Systolic Blood Pressure": ("integer", 60, 250, 3, True, None), "Weight": ("decimal", 2, 300, 1, True, None),
               "Visit date": ("date", None, None, 1, True, None), "Comments": ("text", None, None, 1, False, None)},
}
SUBJECTS = ["BGH-001", "BGH-002", "MRC-001"]
GOOD = {"integer": ["120", "135", "60", "250"], "decimal": ["70.5", "82", "2", "300"], "choice": ["Seated", "Supine"],
        "date": ["2026-01-10", "2026-02-17"], "boolean": ["yes", "No", "true", "0"], "text": ["None reported", "Mild headache"]}
BAD_FORMAT = {"integer": ["abc", "12.5", "NaN"], "decimal": ["heavy", "1,5", "inf"], "choice": ["seated", "Standing"],
              "date": ["10/01/2026", "2026-02-30"], "boolean": ["maybe", "2"]}
OUT_OF_RANGE = {"integer": ["59", "251", "0"], "decimal": ["1.9", "300.1", "-5"]}


def import_cases() -> list[dict]:
    rng = random.Random(1302)
    rows = []
    slots = [(v, n, r) for v, fields in FORM.items() for n, spec in fields.items() for r in range(1, spec[3] + 1)]
    for index in range(420):
        lines, expected = [], []
        used: set[tuple] = set()       # every (subject, visit, field, repeat) already on a line
        clean: list[tuple] = []        # the ones on a line with nothing wrong, safe to duplicate
        for i in range(rng.randint(3, 14)):
            line_no = i + 2
            subject = rng.choice(SUBJECTS)
            visit, name, repeat = rng.choice(slots)
            while (subject, visit, name, repeat) in used:
                subject = rng.choice(SUBJECTS)
                visit, name, repeat = rng.choice(slots)
            kind, _lo, _hi, repeats, required, _choices = FORM[visit][name]
            value = rng.choice(GOOD[kind])
            fault = rng.choice([None, None, None, "format", "range", "visit", "field", "repeat", "duplicate", "subject",
                                "missing", "identifier", "bad_repeat"])
            # One fault per line at most, so each expected problem has one cause.
            if fault == "duplicate" and clean:
                subject, visit, name, repeat = rng.choice(clean)
                lines.append([subject, visit, name, str(repeat), rng.choice(GOOD[FORM[visit][name][0]])])
                expected.append([line_no, "error", "duplicate"])
                continue
            used.add((subject, visit, name, repeat))
            if fault == "bad_repeat":
                lines.append([subject, visit, name, "two", value])
                expected.append([line_no, "error", "repeat"])
                continue
            if fault == "visit":
                lines.append([subject, "Week 99", name, str(repeat), value])
                expected.append([line_no, "error", "visit"])
                continue
            if fault == "field":
                lines.append([subject, visit, "Shoe Size", str(repeat), value])
                expected.append([line_no, "error", "field"])
                continue
            if fault == "repeat":
                beyond = repeats + 1
                while (subject, visit, name, beyond) in used:
                    beyond += 1
                used.add((subject, visit, name, beyond))
                lines.append([subject, visit, name, str(beyond), value])
                expected.append([line_no, "error", "repeat"])
                continue
            if fault == "subject":
                lines.append([f"ZZZ-{line_no:03d}", visit, name, str(repeat), value])
                expected.append([line_no, "error", "subject"])
                continue
            if fault == "format" and kind in BAD_FORMAT:
                value = rng.choice(BAD_FORMAT[kind])
                expected.append([line_no, "error", "format"])
            elif fault == "range" and kind in OUT_OF_RANGE:
                value = rng.choice(OUT_OF_RANGE[kind])
                expected.append([line_no, "warning", "range"])
            elif fault == "missing":
                value = ""
                if required:
                    expected.append([line_no, "warning", "missing"])
            elif fault == "identifier" and kind == "text":
                value = "Call 617-555-0142 to confirm"
                expected.append([line_no, "warning", "identifier"])
            else:
                clean.append((subject, visit, name, repeat))
            lines.append([subject, visit, name, str(repeat), value])
        rows.append({"file": f"import_{index:03d}", "rows": lines, "expected": sorted(expected)})
    return rows


TABLES = {"identifiers.jsonl": identifier_cases, "aging.jsonl": aging_cases, "imports.jsonl": import_cases}


def main() -> None:
    CASES.mkdir(exist_ok=True)
    for name, make in TABLES.items():
        rows = make()
        with open(CASES / name, "w", encoding="utf-8", newline="\n") as f:
            for row in rows:
                f.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
        print(f"{name}: {len(rows)} cases")


if __name__ == "__main__":
    main()
