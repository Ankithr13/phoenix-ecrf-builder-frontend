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

from collections import Counter
from collections.abc import Iterator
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


def _matches(f: FieldDef, where: str, rule: dict, code_counts: Counter[str]) -> bool:
    code = (f.cdash or "").strip().upper()
    if rule.get("not_done"):
        is_visit_date = code in VISIT_DATE_CODES if code in code_counts else "visit date" in f.name.lower()
        return f.allow_not_done and is_visit_date
    codes = rule.get("cdash", [])
    if code in codes and code_counts[code] == 1:
        return True
    # Shared codes (for example, DSDECOD) still need the label and form to disambiguate them.
    if code in code_counts and code not in codes:
        return False
    if rule.get("forms") and not any(w in where.lower() for w in rule["forms"]):
        return False
    name = f.name.lower()
    return name.strip() in rule.get("exact_names", []) or any(phrase in name for phrase in rule.get("names", []))


def _collected_fields(draft: DraftECRF) -> Iterator[tuple[str, str, FieldDef]]:
    for fm in draft.forms:
        for f in fm.fields:
            if f.collected and f.status != "rejected":
                yield fm.visit, fm.form, f


def _guideline_rows(draft: DraftECRF) -> list[dict]:
    collected = list(_collected_fields(draft))
    visits = list(dict.fromkeys(fm.visit for fm in draft.forms if fm.visit != "Foundation"))
    code_counts = Counter(code for g in guidelines() for rule in g["expects"] for code in rule.get("cdash", []))
    rows = []
    for g in guidelines():
        row = {"form": g["name"], "needed": g["needed"], "note": g["note"], "found": [], "missing": [], "where": []}
        if g.get("system"):
            row.update(status="covered", system=g["system"])
            rows.append(row)
            continue
        partly_covered = False
        for rule in g["expects"]:
            hits = [(v, f) for v, fm, f in collected if _matches(f, f"{v} {fm}", rule, code_counts)]
            ok = bool(hits)
            if g.get("per_visit"):
                covered = {v for v, _ in hits}
                without = [v for v in visits if v not in covered]
                ok = bool(visits) and not without
                partly_covered |= len(without) < len(visits)
                if without:
                    row.setdefault("missing_visits", {})[rule["item"]] = without
                    if not rule.get("not_done"):
                        row["visits_without"] = without
            (row["found"] if ok else row["missing"]).append(rule["item"])
            row["where"] += [f"{f.name} ({v})" for v, f in hits[:2]]
        row["where"] = list(dict.fromkeys(row["where"]))[:6]
        if not row["missing"]:
            row["status"] = "present"
        elif row["found"] or partly_covered:
            row["status"] = "partial"
        else:
            row["status"] = "missing" if g["needed"] == "always" else "not_in_form"
        rows.append(row)
    return rows


def _library_entry(f: FieldDef) -> tuple[str, dict] | None:
    code = (f.cdash or "").strip().upper()
    if code:
        for dom, d in cdash.library().items():
            for entry in d["fields"]:
                if entry.get("cdash") == code:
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
        if lib is None:
            continue
        if mine is None:
            out.append(f"no {label} value, library says {float(lib):g}")
        elif float(lib) != float(mine):
            out.append(f"{label} value is {mine:g}, library says {float(lib):g}")
    if entry.get("choices"):
        lib = {_choice(c): c for c in entry["choices"]}
        mine = {_choice(c): c for c in f.choices or []}
        if set(lib) != set(mine):
            extra = sorted(mine[k] for k in set(mine) - set(lib))
            absent = sorted(lib[k] for k in set(lib) - set(mine))
            parts = ([f"not in library: {', '.join(extra)}"] if extra else []) + (
                [f"library also has: {', '.join(absent)}"] if absent else [])
            out.append("choices differ (" + "; ".join(parts) + ")")
    return out


def _library_rows(draft: DraftECRF) -> list[dict]:
    groups: dict[tuple[str, str | None, str | None], dict] = {}
    for visit, form, f in _collected_fields(draft):
        hit = _library_entry(f)
        domain, library_field, differences = None, None, []
        if hit:
            dom, entry = hit
            domain = f"{dom}: {cdash.library()[dom]['label']}"
            library_field = entry["name"]
            differences = _differences(f, entry)
        key = (f.name.lower(), domain, library_field)
        row = groups.setdefault(key, {
            "field": f.name, "visits": [], "library_field": library_field, "domain": domain,
            "result": "matches" if hit else "not_in_library", "differences": [],
        })
        row["visits"].append(visit)
        if differences:
            row["result"] = "differs"
            where = visit if visit == form else f"{visit} / {form}"
            row["differences"].extend(f"{where}: {diff}" for diff in differences)
    for row in groups.values():
        row["visits"] = sorted(set(row["visits"]))
        row["differences"] = sorted(set(row["differences"]))
    return list(groups.values())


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
