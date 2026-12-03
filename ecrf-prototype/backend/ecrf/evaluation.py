"""Scoring an extracted form against an answer key.

CLAUDE.md records that the quote-match threshold "has never been tuned
against ground truth". This module is the measuring half of that: given
the form a person agrees is right for a protocol (the gold form) and the
form the pipeline produced, it reports what was found, what was missed,
what was invented, and how the kept and rejected fields would move at
other thresholds.

It reads two DraftECRF documents and changes nothing. It is a library and
a command-line tool; no route calls it.

    python -m ecrf.evaluation gold.json extracted.json
    python -m ecrf.evaluation gold.json extracted.json --json
    python -m ecrf.evaluation gold.json extracted.json --sweep 70 100 5

How fields are paired: within a visit, by CDASH code when both sides have
one, otherwise by name with case, punctuation and filler words ignored.
Foundation fields are placed by code, not extracted, and are left out.
"""

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass, field

from ecrf.schema import DraftECRF, FieldDef

ATTRIBUTES = ("type", "unit", "min", "max", "choices", "required", "repeats")
_FILLER = {"the", "of", "a", "an", "at", "in", "result", "value", "measurement", "reading", "level"}
_UNIT_SAME = [{"bpm", "beats/min", "beats per minute"}, {"c", "°c", "degc", "celsius"}, {"kg/m2", "kg/m^2"},
              {"ms", "msec"}, {"mmhg", "mm hg"}, {"%", "percent"}]


def name_key(name: str) -> str:
    words = re.findall(r"[a-z0-9]+", name.lower())
    kept = [w for w in words if w not in _FILLER]
    return " ".join(kept or words)


def unit_key(unit: str | None) -> str | None:
    if unit is None:
        return None
    u = unit.strip().lower()
    for group in _UNIT_SAME:
        if u in group or u.replace(" ", "") in group:
            return sorted(group)[0]
    return u.replace(" ", "")


def _same(attr: str, a: FieldDef, b: FieldDef) -> bool:
    x, y = getattr(a, attr), getattr(b, attr)
    if attr == "unit":
        return unit_key(x) == unit_key(y)
    if attr == "choices":
        return sorted(c.strip().lower() for c in x or []) == sorted(c.strip().lower() for c in y or [])
    if attr in ("min", "max"):
        return x == y or (x is not None and y is not None and abs(x - y) < 1e-9)
    return x == y


@dataclass
class Counts:
    gold: int = 0
    extracted: int = 0
    matched: int = 0

    @property
    def precision(self) -> float | None:
        return self.matched / self.extracted if self.extracted else None

    @property
    def recall(self) -> float | None:
        return self.matched / self.gold if self.gold else None

    @property
    def f1(self) -> float | None:
        p, r = self.precision, self.recall
        if p is None or r is None or p + r == 0:
            return None if p is None or r is None else 0.0
        return 2 * p * r / (p + r)

    def as_dict(self) -> dict:
        return {"gold": self.gold, "extracted": self.extracted, "matched": self.matched,
                "precision": self.precision, "recall": self.recall, "f1": self.f1}


@dataclass
class Report:
    overall: Counts = field(default_factory=Counts)
    by_visit: dict[str, Counts] = field(default_factory=dict)
    missed: list[dict] = field(default_factory=list)        # in the gold form, not extracted
    invented: list[dict] = field(default_factory=list)      # extracted, not in the gold form
    wrong: list[dict] = field(default_factory=list)         # paired, with an attribute that differs
    attributes: dict[str, dict] = field(default_factory=dict)
    missing_visits: list[str] = field(default_factory=list)
    extra_visits: list[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        out = asdict(self)
        out["overall"] = self.overall.as_dict()
        out["by_visit"] = {v: c.as_dict() for v, c in self.by_visit.items()}
        return out


def _scored_fields(draft: DraftECRF, include_rejected: bool = False) -> dict[str, list[FieldDef]]:
    out: dict[str, list[FieldDef]] = {}
    for form in draft.forms:
        kept = [f for f in form.fields if f.origin != "foundation" and (include_rejected or f.status != "rejected")]
        if kept or any(f.origin != "foundation" for f in form.fields):
            out[form.visit] = kept
    return out


def pair(gold: list[FieldDef], extracted: list[FieldDef]) -> tuple[list[tuple[FieldDef, FieldDef]], list[FieldDef], list[FieldDef]]:
    """(pairs, gold fields left over, extracted fields left over). Each
    field is used once; a code match is preferred to a name match."""
    left_g, left_e = list(gold), list(extracted)
    pairs: list[tuple[FieldDef, FieldDef]] = []
    for key in (lambda f: f.cdash or None, lambda f: name_key(f.name)):
        for g in list(left_g):
            k = key(g)
            if k is None:
                continue
            hit = next((e for e in left_e if key(e) == k), None)
            if hit is not None:
                pairs.append((g, hit))
                left_g.remove(g)
                left_e.remove(hit)
    return pairs, left_g, left_e


def compare(gold: DraftECRF, extracted: DraftECRF) -> Report:
    report = Report()
    g_visits, e_visits = _scored_fields(gold), _scored_fields(extracted)
    report.missing_visits = [v for v in g_visits if v not in e_visits]
    report.extra_visits = [v for v in e_visits if v not in g_visits]
    tally = {a: {"compared": 0, "correct": 0} for a in ATTRIBUTES}
    for visit in [*g_visits, *report.extra_visits]:
        g, e = g_visits.get(visit, []), e_visits.get(visit, [])
        pairs, missed, invented = pair(g, e)
        counts = Counts(gold=len(g), extracted=len(e), matched=len(pairs))
        report.by_visit[visit] = counts
        report.overall.gold += counts.gold
        report.overall.extracted += counts.extracted
        report.overall.matched += counts.matched
        report.missed += [{"visit": visit, "name": f.name} for f in missed]
        report.invented += [{"visit": visit, "name": f.name, "match_score": f.match_score} for f in invented]
        for gf, ef in pairs:
            differs = []
            for attr in ATTRIBUTES:
                tally[attr]["compared"] += 1
                if _same(attr, gf, ef):
                    tally[attr]["correct"] += 1
                else:
                    differs.append({"attribute": attr, "gold": getattr(gf, attr), "extracted": getattr(ef, attr)})
            if differs:
                report.wrong.append({"visit": visit, "name": gf.name, "differences": differs})
    for t in tally.values():
        t["accuracy"] = t["correct"] / t["compared"] if t["compared"] else None
    report.attributes = tally
    return report


def at_threshold(extracted: DraftECRF, threshold: float) -> DraftECRF:
    """The form as it would stand had the quote check used `threshold`:
    a model field is kept when its measured score reaches it. Fields the
    run rejected come back from the rejection log, by name only, so their
    attributes are not scored."""
    data = extracted.model_dump()
    present = {(form["visit"], f["name"]) for form in data["forms"] for f in form["fields"]}
    by_visit = {form["visit"]: form for form in data["forms"]}
    for r in extracted.rejections:
        if (r.visit, r.name) in present or r.visit not in by_visit:
            continue
        by_visit[r.visit]["fields"].append({
            "name": r.name, "type": "text", "status": "rejected", "verdict": "rejected", "match_score": r.score,
            "source": {"section": r.section or "?", "quote": (r.quote + " " * 20)[: max(20, len(r.quote))]}})
    for form in data["forms"]:
        for f in form["fields"]:
            if f.get("origin", "model") == "foundation" or f.get("match_score") is None:
                continue
            keep = f["match_score"] >= threshold
            if not keep:
                f["status"] = "rejected"
            elif f["status"] == "rejected":
                f["status"] = "draft"
    return DraftECRF.model_validate(data)


def sweep(gold: DraftECRF, extracted: DraftECRF, thresholds: list[float]) -> list[dict]:
    """Precision and recall at each threshold, to see where the knee is."""
    rows = []
    for t in thresholds:
        c = compare(gold, at_threshold(extracted, t)).overall
        rows.append({"threshold": t, **c.as_dict()})
    return rows


def best_threshold(rows: list[dict]) -> float | None:
    """The threshold with the highest F1; the strictest one on a tie."""
    scored = [r for r in rows if r["f1"] is not None]
    if not scored:
        return None
    return max(scored, key=lambda r: (r["f1"], r["threshold"]))["threshold"]


def _pct(x: float | None) -> str:
    return "  n/a" if x is None else f"{100 * x:5.1f}%"


def render(report: Report) -> str:
    o = report.overall
    lines = [f"Fields in the gold form   {o.gold}", f"Fields extracted          {o.extracted}",
             f"Found (in both)           {o.matched}", f"Precision                 {_pct(o.precision)}",
             f"Recall                    {_pct(o.recall)}", f"F1                        {_pct(o.f1)}", "", "By visit"]
    for visit, c in report.by_visit.items():
        lines.append(f"  {visit:<24} gold {c.gold:>3}  extracted {c.extracted:>3}  found {c.matched:>3}  "
                     f"P {_pct(c.precision)}  R {_pct(c.recall)}")
    lines += ["", "Attributes of the fields found"]
    for attr, t in report.attributes.items():
        lines.append(f"  {attr:<10} {t['correct']:>3} of {t['compared']:>3} correct  {_pct(t['accuracy'])}")
    for title, rows in (("Missed", report.missed), ("Invented", report.invented)):
        lines += ["", f"{title} ({len(rows)})"] + [f"  {r['visit']}: {r['name']}" for r in rows]
    lines += ["", f"Wrong attribute ({len(report.wrong)})"]
    for w in report.wrong:
        what = "; ".join(f"{d['attribute']} {d['extracted']!r} should be {d['gold']!r}" for d in w["differences"])
        lines.append(f"  {w['visit']}: {w['name']}: {what}")
    return "\n".join(lines) + "\n"


def load(path: str) -> DraftECRF:
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    return DraftECRF.model_validate(data.get("draft", data))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m ecrf.evaluation",
                                     description="Score an extracted form against a gold form.")
    parser.add_argument("gold")
    parser.add_argument("extracted")
    parser.add_argument("--json", action="store_true", help="print the report as JSON")
    parser.add_argument("--sweep", nargs=3, type=float, metavar=("FROM", "TO", "STEP"),
                        help="also score the form at each quote-match threshold in the range")
    args = parser.parse_args(argv)
    try:
        gold, extracted = load(args.gold), load(args.extracted)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    report = compare(gold, extracted)
    rows = None
    if args.sweep:
        lo, hi, step = args.sweep
        if step <= 0 or hi < lo:
            print("error: --sweep needs FROM <= TO and a positive STEP", file=sys.stderr)
            return 2
        thresholds, t = [], lo
        while t <= hi + 1e-9:
            thresholds.append(round(t, 6))
            t += step
        rows = sweep(gold, extracted, thresholds)
    if args.json:
        out = report.as_dict()
        if rows is not None:
            out["sweep"], out["best_threshold"] = rows, best_threshold(rows)
        print(json.dumps(out, indent=2))
        return 0
    print(render(report), end="")
    if rows is not None:
        print("\nThreshold sweep")
        for r in rows:
            print(f"  {r['threshold']:>6g}  kept {r['extracted']:>3}  P {_pct(r['precision'])}  R {_pct(r['recall'])}  F1 {_pct(r['f1'])}")
        print(f"Best F1 at threshold {best_threshold(rows):g}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
