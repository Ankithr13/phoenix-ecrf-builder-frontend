"""CDASH enrichment. Deterministic, no model.

After extraction and verification, each surviving field is matched against
the library by name (aliases first, then fuzzy). A match attaches the CDASH
code and domain, and fills in type, unit or range the model left blank.

It never adds fields the model did not produce. Anything the library thinks
is missing is returned separately as a suggestion, clearly labelled as not
coming from the protocol, so the grounding guarantee stays honest.
"""

from functools import lru_cache

import yaml
from rapidfuzz import fuzz, process

from ecrf.config import config
from ecrf.schema import FieldDef, VisitForm


@lru_cache(maxsize=1)
def library() -> dict:
    with open(config.data_dir / "cdash_library.yaml") as f:
        return yaml.safe_load(f)["domains"]


@lru_cache(maxsize=1)
def _index() -> dict[str, tuple[str, dict]]:
    """lowercase name/alias -> (domain, field entry)"""
    idx: dict[str, tuple[str, dict]] = {}
    for dom, d in library().items():
        for fld in d["fields"]:
            idx[fld["name"].lower()] = (dom, fld)
            for a in fld.get("aliases", []):
                idx[a.lower()] = (dom, fld)
    return idx


def match(name: str, min_score: int = 85) -> tuple[str, dict] | None:
    idx = _index()
    key = name.strip().lower()
    if key in idx:
        return idx[key]
    best = process.extractOne(key, list(idx.keys()), scorer=fuzz.token_set_ratio)
    if best and best[1] >= min_score:
        return idx[best[0]]
    return None


def _fmt(v: float) -> str:
    return str(int(v)) if float(v).is_integer() else str(v)


# Spellings of one unit, so "msec" and "ms" or "°F" and "F" compare equal.
_UNIT_NAMES = {
    "ms": "ms", "msec": "ms", "millisecond": "ms", "milliseconds": "ms",
    "c": "c", "°c": "c", "degc": "c", "celsius": "c", "f": "f", "°f": "f", "degf": "f", "fahrenheit": "f",
    "kg": "kg", "kilogram": "kg", "kilograms": "kg", "lb": "lb", "lbs": "lb", "pound": "lb", "pounds": "lb",
    "cm": "cm", "m": "m", "metre": "m", "meter": "m", "metres": "m", "meters": "m",
    "in": "in", "inch": "in", "inches": "in", "mmhg": "mmhg", "kpa": "kpa",
    "bpm": "bpm", "beats/min": "bpm", "beatsperminute": "bpm", "/min": "bpm",
    "mg/dl": "mg/dl", "mmol/l": "mmol/l",
}
# Conversions this module trusts, from the library's unit to the field's.
_CONVERT = {
    ("c", "f"): lambda v: v * 9 / 5 + 32, ("f", "c"): lambda v: (v - 32) * 5 / 9,
    ("kg", "lb"): lambda v: v / 0.45359237, ("lb", "kg"): lambda v: v * 0.45359237,
    ("cm", "in"): lambda v: v / 2.54, ("in", "cm"): lambda v: v * 2.54,
    ("cm", "m"): lambda v: v / 100, ("m", "cm"): lambda v: v * 100,
    ("mmhg", "kpa"): lambda v: v * 0.133322, ("kpa", "mmhg"): lambda v: v / 0.133322,
}
# Conversions that depend on the substance, by CDASH code: mg/dL to mmol/L
# is a different factor for every analyte.
_CONVERT_FOR = {
    "GLUC": {("mg/dl", "mmol/l"): lambda v: v / 18.016, ("mmol/l", "mg/dl"): lambda v: v * 18.016},
}


def _unit_key(unit: str) -> str:
    u = unit.strip().lower().replace(" ", "")
    return _UNIT_NAMES.get(u, u)


def _bound_in(value: float | None, library_unit: str | None, field_unit: str | None,
              code: str | None = None) -> float | None:
    """A library bound in the field's own unit. None when the units differ and
    there is no conversion for them: a range in the wrong unit is worse than
    no suggestion (a Celsius 30-45 on a Fahrenheit field refuses 98.6)."""
    if value is None or not library_unit or not field_unit:
        return value
    a, b = _unit_key(library_unit), _unit_key(field_unit)
    if a == b:
        return value
    convert = _CONVERT.get((a, b)) or _CONVERT_FOR.get(code or "", {}).get((a, b))
    return None if convert is None else round(convert(value), 1)


def enrich(field: FieldDef) -> FieldDef:
    """Attach the code and fill gaps from the library. Two kinds of range
    exist in the library: min/max transcribed from the client document, and
    suggest_min/suggest_max, wide plausibility limits added for fields the
    client document leaves open. Both are recorded in field.suggested so the
    reviewer can see what the protocol did not say."""
    hit = match(field.name)
    if not hit:
        return field
    dom, entry = hit
    field.cdash = entry.get("cdash")
    field.domain = dom
    filled: list[str] = []
    if field.unit is None and entry.get("unit"):
        field.unit = entry["unit"]
        filled.append("unit")
    lo = _bound_in(entry.get("min", entry.get("suggest_min")), entry.get("unit"), field.unit, entry.get("cdash"))
    hi = _bound_in(entry.get("max", entry.get("suggest_max")), entry.get("unit"), field.unit, entry.get("cdash"))
    if field.min is None and lo is not None:
        field.min = lo
        filled.append("min")
    if field.max is None and hi is not None:
        field.max = hi
        filled.append("max")
    if field.choices is None and entry.get("choices"):
        field.choices = entry["choices"]
        filled.append("choices")
    # Added to what the protocol text search (hints.fill, which runs first)
    # already filled in, never in place of it. The label is the weakest
    # source of anything suggested; the protocol's own finding stays in the
    # note, with its quote.
    if filled:
        field.suggested = [*field.suggested, *filled]
        field.suggested_from = "library"
    if filled and field.issue == "missing":
        parts = []
        if "min" in filled or "max" in filled:
            parts.append(f"range {_fmt(field.min) if field.min is not None else '…'}"
                         f" to {_fmt(field.max) if field.max is not None else '…'}")
        if "unit" in filled:
            parts.append(f"unit {field.unit}")
        if "choices" in filled:
            parts.append("choices " + " / ".join(field.choices or []))
        field.issue_note = ((field.issue_note or "").rstrip() + " Suggested from the CDASH library "
                            f"({field.cdash}): {', '.join(parts)}. The protocol does not state this; "
                            "approve to accept the suggestion or edit it first.").strip()
    return field


def suggestions(form: VisitForm) -> list[dict]:
    """Standard fields the library has for the domains present in this form
    that the model did NOT produce. Not grounded in the protocol. Shown to
    the reviewer as 'the library also defines these', nothing more."""
    present = {f.cdash for f in form.fields if f.cdash}
    domains = {f.domain for f in form.fields if f.domain}
    out = []
    for dom in domains:
        for entry in library()[dom]["fields"]:
            if entry["cdash"] not in present:
                out.append({"domain": dom, "name": entry["name"],
                            "cdash": entry["cdash"], "type": entry.get("type"),
                            "unit": entry.get("unit")})
    return out
