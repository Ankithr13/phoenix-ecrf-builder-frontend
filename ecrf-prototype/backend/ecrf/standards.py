"""Check a form against Phoenix's own standards. Deterministic, no model.

Two references, both Phoenix's:

1. The eCRF Completion Guidelines, section 4, form by form
   (data/completion_guidelines.yaml). Does the form collect what the
   guideline says each kind of form should collect?
2. The CRF library (data/cdash_library.yaml, the one cdash.py uses). For
   each field the library also defines, do type, unit, range and choices
   agree with it?

Neither changes the form. The report is for the builder and data manager to
read before the form is locked.
"""

from functools import lru_cache

import yaml

from ecrf import cdash
from ecrf.config import config
from ecrf.schema import DraftECRF, FieldDef

NUMERIC = {"integer", "decimal"}
VISIT_DATE_CODES = {"SVSTDTC", "VISITDAT"}
# Spellings of one unit. Anything else that differs is reported.
SAME_UNIT = [{"ms", "msec"}, {"bpm", "beats/min", "/min"}, {"c", "°c", "degc"}, {"kg/m2", "kg/m^2", "kg/m²"}]


def _unit(u: str) -> str:
    u = u.strip().lower()
    for group in SAME_UNIT:
        if u in group:
            return min(group)
    return u


def _choice(c: str) -> str:
    """Compare choices on letters and digits only: "Abnormal - clinically
    significant" and "Abnormal clinically significant" are the same answer."""
    return "".join(ch for ch in c.lower() if ch.isalnum())


@lru_cache(maxsize=1)
def guidelines() -> list[dict]:
    with open(config.data_dir / "completion_guidelines.yaml") as f:
        return yaml.safe_load(f)["forms"]


def _is_visit_date(f: FieldDef) -> bool:
    return (f.cdash or "") in VISIT_DATE_CODES or "visit date" in f.name.lower()


def _matches(f: FieldDef, where: str, rule: dict) -> bool:
    if rule.get("forms") and not any(w in where.lower() for w in rule["forms"]):
        return False
    codes = set(rule.get("cdash", []))
    if codes & VISIT_DATE_CODES:
        return _is_visit_date(f)
    if _is_visit_date(f):
        return False
    if f.cdash and f.cdash in codes:
        return True
    name = f.name.lower()
    return any(phrase in name for phrase in rule.get("names", []))


def _where(visit: str, form: str) -> str:
    return f"{visit} {form}"


def _guideline_rows(draft: DraftECRF) -> list[dict]:
    collected = [(fm.visit, fm.form, f) for fm in draft.forms for f in fm.fields if f.collected]
    visits = list(dict.fromkeys(fm.visit for fm in draft.forms))
    rows = []
    for g in guidelines():
        row = {"form": g["name"], "needed": g["needed"], "note": g["note"], "found": [], "missing": [], "where": []}
        if g.get("system"):
            row.update(status="covered", system=g["system"])
            rows.append(row)
            continue
        for rule in g["expects"]:
            if rule.get("not_done"):
                hits = [(v, fm, f) for v, fm, f in collected if _is_visit_date(f) and f.allow_not_done]
                ok = bool(hits)
            elif g.get("per_visit"):
                hits = [(v, fm, f) for v, fm, f in collected if _matches(f, _where(v, fm), rule)]
                # Foundation is the registration form, not a visit.
                need = [v for v in visits if v != "Foundation"]
                without = [v for v in need if not any(h[0] == v for h in hits)]
                ok = bool(need) and not without
                if without:
                    row.setdefault("visits_without", []).extend(without)
            else:
                hits = [(v, fm, f) for v, fm, f in collected if _matches(f, _where(v, fm), rule)]
                ok = bool(hits)
            (row["found"] if ok else row["missing"]).append(rule["item"])
            row["where"] += [f"{f.name} ({v})" for v, _fm, f in hits[:2]]
        row["where"] = list(dict.fromkeys(row["where"]))[:6]
        if not row["missing"]:
            row["status"] = "present"
        elif row["found"]:
            row["status"] = "partial"
        else:
            row["status"] = "missing" if g["needed"] == "always" else "not_in_form"
        rows.append(row)
    return rows


def _library_entry(f: FieldDef) -> tuple[str, dict] | None:
    if f.cdash:
        for dom, d in cdash.library().items():
            for entry in d["fields"]:
                if entry.get("cdash") == f.cdash:
                    return dom, entry
    return cdash.match(f.name)


def _differences(f: FieldDef, entry: dict) -> list[str]:
    out = []
    want_type = entry.get("type")
    if want_type and not (want_type == f.type or {want_type, f.type} <= NUMERIC):
        out.append(f"type is {f.type}, library says {want_type}")
    if entry.get("unit") and f.unit and _unit(entry["unit"]) != _unit(f.unit):
        out.append(f"unit is {f.unit}, library says {entry['unit']}")
    if entry.get("unit") and not f.unit and f.type in NUMERIC:
        out.append(f"no unit, library says {entry['unit']}")
    for side, label in (("min", "lowest"), ("max", "highest")):
        lib, mine = entry.get(side), getattr(f, side)
        if lib is not None and mine is not None and float(lib) != float(mine):
            out.append(f"{label} value is {mine:g}, library says {float(lib):g}")
    if entry.get("choices") and f.choices:
        lib = {_choice(c): c for c in entry["choices"]}
        mine = {_choice(c): c for c in f.choices}
        if set(lib) != set(mine):
            extra = sorted(mine[k] for k in set(mine) - set(lib))
            absent = sorted(lib[k] for k in set(lib) - set(mine))
            parts = ([f"not in library: {', '.join(extra)}"] if extra else []) + (
                [f"library also has: {', '.join(absent)}"] if absent else [])
            out.append("choices differ (" + "; ".join(parts) + ")")
    return out


def _library_rows(draft: DraftECRF) -> list[dict]:
    seen: dict[str, dict] = {}
    for fm in draft.forms:
        for f in fm.fields:
            if not f.collected:
                continue
            key = f.name.lower()
            if key in seen:
                seen[key]["visits"].append(fm.visit)
                continue
            hit = _library_entry(f)
            row = {"field": f.name, "visits": [fm.visit], "library_field": None, "domain": None,
                   "result": "not_in_library", "differences": []}
            if hit:
                dom, entry = hit
                diffs = _differences(f, entry)
                row.update(library_field=entry["name"], domain=f"{dom}: {cdash.library()[dom]['label']}",
                           result="differs" if diffs else "matches", differences=diffs)
            seen[key] = row
    for row in seen.values():
        row["visits"] = list(dict.fromkeys(row["visits"]))
    return list(seen.values())


def check(draft: DraftECRF) -> dict:
    guideline = _guideline_rows(draft)
    library = _library_rows(draft)
    in_library = [r for r in library if r["result"] != "not_in_library"]
    matches = [r for r in in_library if r["result"] == "matches"]
    expected = [r for r in guideline if r["status"] != "covered" and r["needed"] == "always"]
    expected_items = sum(len(r["found"]) + len(r["missing"]) for r in expected)
    found_items = sum(len(r["found"]) for r in expected)
    return {
        "summary": {
            "fields": len(library),
            "in_library": len(in_library),
            "library_matches": len(matches),
            "library_differs": len(in_library) - len(matches),
            "library_match_percent": round(100 * len(matches) / len(in_library)) if in_library else None,
            "guideline_items": expected_items,
            "guideline_found": found_items,
            "guideline_percent": round(100 * found_items / expected_items) if expected_items else None,
        },
        "guidelines": guideline,
        "library": library,
        "references": {
            "guidelines": "Phoenix eCRF Completion Guidelines, section 4 (form by form)",
            "library": "Phoenix CRF library: CDASH modules DM, VS, EG, LB and AE",
        },
    }
