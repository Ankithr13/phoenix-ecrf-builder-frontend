"""Writes cases/engine.jsonl: one edit check, one patient's answers, and the
failures the check must report.

    python tests/s05_edit_checks/make_cases.py

`reference()` below is a second evaluator written from the rules in
docs/edit-checks.md. It shares no code with ecrf.checks.engine and is
deliberately plain: one function per rule, no tables of operators.
"""

import datetime
import json
import random
from pathlib import Path

CASES = Path(__file__).parent / "cases"
A, B, C, D = "field-a", "field-b", "field-c", "field-d"


# ------------------------------------------------------------ the reference

def real_values(answers):
    """repeat -> value, for answers that carry a value."""
    return {rep: v for v, completion, rep in answers if completion == "value" and v not in (None, "")}


def answered(answers) -> bool:
    return any(completion != "value" or v not in (None, "") for v, completion, rep in answers)


def number(v):
    if isinstance(v, bool):
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def holds(x, op, y) -> bool:
    nx, ny = number(x), number(y)
    if nx is not None and ny is not None:
        x, y = nx, ny
    else:
        x, y = str(x).casefold(), str(y).casefold()
    if op == "<":
        return x < y
    if op == "<=":
        return x <= y
    if op == ">":
        return x > y
    if op == ">=":
        return x >= y
    if op == "==":
        return x == y
    return x != y


def as_date(v):
    try:
        return datetime.date.fromisoformat(str(v))
    except ValueError:
        return None


def reference(case) -> list[list]:
    kind, logic, answers = case["type"], case["logic"], case["answers"]
    fid = case["field_ids"][0]
    mine = answers.get(fid, [])
    if kind == "required":
        return [] if answered(mine) else [[fid, 1]]
    if kind == "range":
        out = []
        for v, completion, rep in mine:
            x = number(v) if completion == "value" else None
            if x is None:
                continue
            if (logic.get("min") is not None and x < logic["min"]) or (logic.get("max") is not None and x > logic["max"]):
                out.append([fid, rep])
        return out
    if kind == "format":
        out = []
        for v, completion, rep in mine:
            if completion != "value" or v in (None, ""):
                continue
            if not format_ok(logic, v):
                out.append([fid, rep])
        return out
    if kind in ("cross_field", "cross_form"):
        a, b = real_values(answers.get(logic["a"], [])), real_values(answers.get(logic["b"], []))
        if not a or not b:
            return []
        op = logic.get("op", "<")
        out = []
        if len(a) > 1 and len(b) > 1:
            for rep in sorted(a):
                if rep in b and not holds(a[rep], op, b[rep]):
                    out.append([logic["a"], rep])
        elif len(b) == 1:
            other = next(iter(b.values()))
            for rep in sorted(a):
                if not holds(a[rep], op, other):
                    out.append([logic["a"], rep])
        else:
            rep_a = next(iter(a))
            for rep in sorted(b):
                if not holds(a[rep_a], op, b[rep]):
                    out.append([logic["a"], rep_a])
        return out
    if kind == "temporal":
        a, b = real_values(answers.get(logic["a"], [])), real_values(answers.get(logic["b"], []))
        if not a or not b:
            return []
        first_a, first_b = a[min(a)], b[min(b)]
        if logic.get("granularity", "day") == "year":
            try:
                x, y = int(str(first_a)[:4]), int(str(first_b)[:4])
            except ValueError:
                return []
        else:
            x, y = as_date(first_a), as_date(first_b)
            if x is None or y is None:
                return []
        op = logic.get("op", "before")
        ok = {"before": x < y, "on_or_before": x <= y, "after": x > y, "on_or_after": x >= y}[op]
        return [] if ok else [[logic["a"], 1]]
    if kind == "conditional":
        trigger = answers.get(logic["if_field"], [])
        if "equals" in logic:
            vals = real_values(trigger)
            if not vals or str(vals[min(vals)]).casefold() != str(logic["equals"]).casefold():
                return []
        elif not answered(trigger):
            return []
        for needed in logic.get("then_required", []):
            if not answered(answers.get(needed, [])):
                return [[needed, 1]]
        any_of = logic.get("then_any", [])
        if any_of:
            hit = False
            for other in any_of:
                vals = real_values(answers.get(other, []))
                if vals and vals[min(vals)] != "No":
                    hit = True
            if not hit:
                return [[logic["if_field"], 1]]
        if logic.get("then_no_later_data"):
            order, where = case["visit_order"], case["visit_of"]
            at = where.get(logic["if_field"])
            if at in order:
                later = order[order.index(at) + 1:]
                for other, given in answers.items():
                    if where.get(other) in later and answered(given):
                        return [[logic["if_field"], 1]]
        return []
    return []   # manual checks are never evaluated


def first_values_only(case) -> list[list]:
    """The earlier, simpler rule some branches still have: a check reports
    one failure at most, and a comparison looks only at the first real
    value of each field instead of pairing repeats."""
    kind, logic, answers = case["type"], case["logic"], case["answers"]
    if kind not in ("cross_field", "cross_form"):
        return reference(case)[:1]
    a, b = real_values(answers.get(logic["a"], [])), real_values(answers.get(logic["b"], []))
    if not a or not b:
        return []
    first_a = next(v for v, completion, rep in answers[logic["a"]] if completion == "value" and v not in (None, ""))
    first_b = next(v for v, completion, rep in answers[logic["b"]] if completion == "value" and v not in (None, ""))
    return [] if holds(first_a, logic.get("op", "<"), first_b) else [[logic["a"], 1]]


def format_ok(logic, v) -> bool:
    kind = logic.get("kind")
    if kind == "date":
        return as_date(v) is not None
    if kind == "integer":
        x = number(v)
        return x is not None and x == int(x)
    if kind == "decimal":
        if number(v) is None:
            return False
        if logic.get("max_decimals") is None:
            return True
        text = str(v)
        if "e" in text.lower():
            return True   # not generated; exponent notation is outside these cases
        return len(text.split(".")[1]) <= logic["max_decimals"] if "." in text else True
    if kind == "pattern":
        import re
        return re.fullmatch(logic.get("pattern", ""), str(v)) is not None
    return True


# ------------------------------------------------------------------ cases

def case(kind, logic, answers, field_ids=None, note="", visit_of=None, visit_order=None):
    c = {"type": kind, "logic": logic, "answers": answers, "field_ids": field_ids or [A], "note": note,
         "visit_of": visit_of or {}, "visit_order": visit_order or []}
    c["expected"] = reference(c)
    c["expected_first_values_only"] = first_values_only(c)
    return c


def val(v, rep=1):
    return [v, "value", rep]


def marked(completion, rep=1):
    return [None, completion, rep]


def required_cases(rng):
    out = [case("required", {}, {}, note="nothing entered")]
    for v in [0, "0", False, "No", "x", 5, 0.0, " "]:
        out.append(case("required", {}, {A: [val(v)]}, note="a real answer, including zero and No"))
    for v in [None, ""]:
        out.append(case("required", {}, {A: [val(v)]}, note="blank"))
        out.append(case("required", {}, {A: [val(v), val(7, 2)]}, note="blank first repeat, real second"))
        out.append(case("required", {}, {A: [val(v), val(v, 2), val(v, 3)]}, note="every repeat blank"))
    for completion in ["not_done", "not_applicable", "unknown"]:
        out.append(case("required", {}, {A: [marked(completion)]}, note=f"{completion} counts as answered"))
    out.append(case("required", {}, {B: [val(5)]}, note="another field answered, not this one"))
    for _ in range(120):
        answers = [rng.choice([val(None, r), val("", r), val(rng.randint(0, 9), r), marked("not_done", r)])
                   for r in range(1, rng.randint(1, 4) + 1)]
        out.append(case("required", {}, {A: answers}, note="random repeats"))
    return out


def range_cases(rng):
    out = []
    for lo, hi in [(60, 250), (None, 250), (60, None), (None, None), (0, 0), (-5, 5), (1.1, 44.4)]:
        probes = [x for x in [lo, hi] if x is not None]
        values = {0, 1, -1, 1000, -1000}
        for p in probes:
            values |= {p, p - 1, p + 1, p - 0.1, p + 0.1}
        for v in sorted(values):
            out.append(case("range", {"min": lo, "max": hi}, {A: [val(v)]}, note="boundary"))
            out.append(case("range", {"min": lo, "max": hi}, {A: [val(str(v))]}, note="number typed as text"))
    for bad in ["abc", "", None, True, "12abc"]:
        out.append(case("range", {"min": 1, "max": 2}, {A: [val(bad)]}, note="not a number is not out of range"))
    for completion in ["not_done", "not_applicable", "unknown"]:
        out.append(case("range", {"min": 1, "max": 2}, {A: [[999, completion, 1]]}, note="marked answers are skipped"))
    for _ in range(450):
        lo = rng.randint(0, 100)
        hi = lo + rng.randint(0, 100)
        answers = [val(rng.randint(lo - 30, hi + 30), r) for r in range(1, rng.randint(1, 3) + 1)]
        out.append(case("range", {"min": lo, "max": hi}, {A: answers}, note="random repeats"))
    return out


def format_cases(rng):
    out = []
    dates = ["2026-01-05", "2024-02-29", "2023-02-29", "2026-13-01", "2026-00-10", "05/01/2026", "2026-1-5",
             "20260105", "yesterday", "2026-01-05T10:00", "1899-12-31", "9999-12-31", " 2026-01-05"]
    for d in dates:
        out.append(case("format", {"kind": "date"}, {A: [val(d)]}, note="date"))
    ints = [0, 1, -1, "5", "5.0", 5.0, "5.5", 5.5, "abc", "1e3", " 7 ", "0x10", True, "--3", "1,000"]
    for v in ints:
        out.append(case("format", {"kind": "integer"}, {A: [val(v)]}, note="integer"))
    decs = ["1", "1.5", "1.50", "1.234", "0.1", "-2.75", "abc", "1.2.3", ".5", "5.", "1,5"]
    for v in decs:
        for places in [None, 0, 1, 2, 3]:
            out.append(case("format", {"kind": "decimal", "max_decimals": places}, {A: [val(v)]}, note="decimal places"))
    patterns = [(r"[A-Z]{3}-\d{3}", ["BGH-001", "bgh-001", "BGH-01", "BGH-0011", "XBGH-001"]),
                (r"\d{2}:\d{2}", ["09:30", "9:30", "09:300", "ab:cd"]),
                (r"(Yes|No)", ["Yes", "No", "yes", "Maybe", "Yes "]),
                (r"v\d+(\.\d+)?", ["v1", "v1.2", "v", "1.2", "v1.2.3"])]
    for pat, values in patterns:
        for v in values:
            out.append(case("format", {"kind": "pattern", "pattern": pat}, {A: [val(v)]}, note="pattern"))
    for v in [None, ""]:
        for kind in ["date", "integer", "decimal", "pattern"]:
            out.append(case("format", {"kind": kind, "pattern": "x"}, {A: [val(v)]}, note="a blank has no format"))
    out.append(case("format", {"kind": "date"}, {A: [["junk", "not_done", 1]]}, note="marked answers are skipped"))
    out.append(case("format", {"kind": "unheard-of"}, {A: [val("anything")]}, note="an unknown kind passes"))
    for _ in range(200):
        answers = [val(rng.choice(["2026-01-05", "nope", "", "2026-02-30", "2025-12-31"]), r)
                   for r in range(1, rng.randint(1, 4) + 1)]
        out.append(case("format", {"kind": "date"}, {A: answers}, note="random repeats"))
    return out


OPS = ["<", "<=", ">", ">=", "==", "!="]


def cross_cases(rng):
    out = []
    for kind in ["cross_field", "cross_form"]:
        for op in OPS:
            for a, b in [(80, 120), (120, 80), (100, 100), ("80", 120), (80.0, "80"), (-1, 0)]:
                out.append(case(kind, {"a": A, "b": B, "op": op}, {A: [val(a)], B: [val(b)]}, [A, B], "single pair"))
            for a, b in [("Yes", "yes"), ("No", "Yes"), ("abc", "abd"), ("", "x"), ("10", "9a")]:
                out.append(case(kind, {"a": A, "b": B, "op": op}, {A: [val(a)], B: [val(b)]}, [A, B], "text compares without case"))
    out.append(case("cross_field", {"a": A, "b": B}, {A: [val(90)], B: [val(80)]}, [A, B], "the default operator is <"))
    for missing in [{A: [val(5)]}, {B: [val(5)]}, {}, {A: [val(None)], B: [val(5)]}, {A: [marked("not_done")], B: [val(5)]}]:
        out.append(case("cross_field", {"a": A, "b": B, "op": "<"}, missing, [A, B], "one side missing passes"))
    for _ in range(500):
        op = rng.choice(OPS)
        na, nb = rng.choice([1, 1, 2, 3]), rng.choice([1, 1, 2, 3])
        drop = rng.random() < 0.2

        def readings(n, drop=drop):
            return [val(rng.choice([None, rng.randint(60, 140)]) if drop else rng.randint(60, 140), r)
                    for r in range(1, n + 1)]

        out.append(case("cross_field", {"a": A, "b": B, "op": op}, {A: readings(na), B: readings(nb)}, [A, B],
                        f"{na} readings against {nb}"))
    return out


def temporal_cases(rng):
    out = []
    days = ["2026-01-04", "2026-01-05", "2026-01-06"]
    for op in ["before", "on_or_before", "after", "on_or_after"]:
        for a in days:
            out.append(case("temporal", {"a": A, "b": B, "op": op}, {A: [val(a)], B: [val("2026-01-05")]}, [A, B], "by day"))
        for a in ["1969", "1970", "1971", 1970, "1970-06-15"]:
            out.append(case("temporal", {"a": A, "b": B, "op": op, "granularity": "year"},
                            {A: [val(a)], B: [val("1970-12-31")]}, [A, B], "by year"))
    out.append(case("temporal", {"a": A, "b": B}, {A: [val("2026-01-06")], B: [val("2026-01-05")]}, [A, B],
                    "the default operator is before"))
    for answers in [{A: [val("2026-01-05")]}, {B: [val("2026-01-05")]}, {A: [val("junk")], B: [val("2026-01-05")]},
                    {A: [val("2026-01-05")], B: [val("05/01/2026")]}, {A: [marked("not_done")], B: [val("2026-01-05")]},
                    {A: [val("")], B: [val("2026-01-05")]}]:
        out.append(case("temporal", {"a": A, "b": B, "op": "before"}, answers, [A, B], "missing or unreadable passes"))
    start = datetime.date(2025, 1, 1)
    for _ in range(420):
        a = start + datetime.timedelta(days=rng.randint(0, 700))
        b = a + datetime.timedelta(days=rng.choice([-400, -30, -1, 0, 0, 1, 30, 400]))
        op = rng.choice(["before", "on_or_before", "after", "on_or_after"])
        gran = rng.choice(["day", "day", "year"])
        logic = {"a": A, "b": B, "op": op}
        if gran == "year":
            logic["granularity"] = "year"
        out.append(case("temporal", logic, {A: [val(a.isoformat())], B: [val(b.isoformat())]}, [A, B], f"random, by {gran}"))
    return out


def conditional_cases(rng):
    out = []
    order = ["Foundation", "Screening", "Day 1", "Week 4"]
    for trigger in ["Yes", "yes", "YES", "No", "", None, "Maybe"]:
        for then in [None, "", "2026-01-05"]:
            out.append(case("conditional", {"if_field": A, "equals": "Yes", "then_required": [B]},
                            {A: [val(trigger)], B: [val(then)]}, [A, B], "equals, then required"))
    for a in [[val("Completed")], [val("")], [marked("unknown")], []]:
        for b in [[val("2026-01-05")], [val(None)], [marked("not_done")]]:
            for c in [[val("reason")], []]:
                out.append(case("conditional", {"if_field": A, "then_required": [B, C]}, {A: a, B: b, C: c}, [A, B, C],
                                "answered at all, then two fields required"))
    for serious in ["Yes", "No", None]:
        for b in ["Yes", "No", None, ""]:
            for c in ["Yes", "No", None]:
                out.append(case("conditional", {"if_field": A, "equals": "Yes", "then_any": [B, C]},
                                {A: [val(serious)], B: [val(b)], C: [val(c)]}, [A, B, C], "serious needs one criterion"))
    where = {A: "Foundation", B: "Foundation", C: "Screening", D: "Week 4"}
    for eligible in ["No", "Yes", None, "no"]:
        for later in [{}, {C: [val(5)]}, {D: [marked("not_done")]}, {C: [val(None)]}, {B: [val(1)]}, {C: [val(0)], D: [val(1)]}]:
            out.append(case("conditional", {"if_field": A, "equals": "No", "then_no_later_data": True},
                            {A: [val(eligible)], **later}, [A], "not eligible but later data", where, order))
    out.append(case("conditional", {"if_field": A, "equals": "No", "then_no_later_data": True},
                    {A: [val("No")], C: [val(5)]}, [A], "visit of the trigger unknown", {C: "Screening"}, order))
    for _ in range(300):
        logic = {"if_field": A, "equals": rng.choice(["Yes", "No"])}
        style = rng.choice(["required", "any", "later"])
        if style == "required":
            logic["then_required"] = rng.sample([B, C, D], rng.randint(1, 3))
        elif style == "any":
            logic["then_any"] = rng.sample([B, C, D], rng.randint(1, 3))
        else:
            logic["then_no_later_data"] = True
        answers = {A: [val(rng.choice(["Yes", "No", None]))]}
        for f in (B, C, D):
            if rng.random() < 0.6:
                answers[f] = [val(rng.choice(["Yes", "No", None, 3]))]
        out.append(case("conditional", logic, answers, [A, B, C, D], f"random, {style}", where, order))
    return out


def manual_cases(rng):
    return [case("manual", {}, {A: [val(v)]}, note="a manual check is never evaluated") for v in [None, 5, "x"]]


def engine_cases() -> list[dict]:
    rng = random.Random(505)
    rows = []
    for make in (required_cases, range_cases, format_cases, cross_cases, temporal_cases, conditional_cases, manual_cases):
        rows += make(rng)
    return rows


TABLES = {"engine.jsonl": engine_cases}


def main() -> None:
    CASES.mkdir(exist_ok=True)
    for name, make in TABLES.items():
        rows = make()
        with open(CASES / name, "w", encoding="utf-8", newline="\n") as f:
            for row in rows:
                f.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
        failing = sum(bool(r["expected"]) for r in rows)
        print(f"{name}: {len(rows)} cases, {failing} expect a failure")


if __name__ == "__main__":
    main()
