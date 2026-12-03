"""Building data-entry requests.

`clean_visit` gives one complete, plausible set of readings for a visit:
every value inside its range, dates in order, derived fields left for the
server to work out. Tests then change the one thing they are about."""

from ecrf import derive
from ecrf.schema import FieldDef
from ecrf_testkit import forms

# Dates that satisfy the date checks: consent first, then each visit later
# than the one before. All in the past, so "not in the future" holds too.
CONSENT_DATE = "2026-01-05"
VISIT_DATES = {
    "Screening": "2026-01-10",
    "Day 1": "2026-01-20",
    "Week 4": "2026-02-17",
    "Week 12": "2026-04-14",
    "Early Termination": "2026-04-20",
}
DEFAULT_VISIT_DATE = "2026-03-01"
BIRTH_YEAR = 1970

# What a derived quantity needs before the server can compute it.
_NEEDS = {
    "bmi": ({"weight", "height"},), "bsa": ({"weight", "height"},),
    "map": ({"sbp", "dbp"},), "pulse_pressure": ({"sbp", "dbp"},),
    "qtcf": ({"qt", "rr"}, {"qt", "hr"}), "egfr": ({"creat"},),
    "age_at_consent": ({"birth_year", "consent_date"},),
}


def reading(field_name: str, value=None, repeat: int = 1, completion_status: str = "value",
            completion_reason: str | None = None) -> dict:
    out = {"field_name": field_name, "repeat_num": repeat, "value": value}
    if completion_status != "value":
        out["completion_status"] = completion_status
        out["completion_reason"] = completion_reason
    return out


def not_done(field_name: str, reason: str = "Not performed at this visit", repeat: int = 1) -> dict:
    return reading(field_name, None, repeat, "not_done", reason)


def payload(protocol_id: int, subject: str, visit: str, readings: list[dict], reason: str | None = None) -> dict:
    return {"protocol_id": protocol_id, "subject_id": subject, "visit": visit, "readings": readings,
            "reason": reason}


def one(protocol_id: int, subject: str, visit: str, field_name: str, value, repeat: int = 1,
        reason: str | None = None) -> dict:
    """A request that enters a single value."""
    return payload(protocol_id, subject, visit, [reading(field_name, value, repeat)], reason)


def submit_body(protocol_id: int, subject: str, visit: str) -> dict:
    return {"protocol_id": protocol_id, "subject_id": subject, "visit": visit}


def _as_field(f: dict) -> FieldDef:
    return FieldDef.model_validate(f)


def computed_by_server(visit_fields: list[dict]) -> set[str]:
    """Names of derived fields whose inputs are on the same visit, so the
    server fills them in and a test should not type them."""
    defs = [_as_field(f) for f in visit_fields]
    have = {derive.role_of(f, derive.INPUTS) for f in defs} - {None}
    out = set()
    for f in defs:
        key = derive.role_of(f, derive.DERIVED)
        if key and any(need <= have for need in _NEEDS.get(key, ())):
            out.add(f.name)
    return out


def plausible(f: dict, visit: str, repeat: int = 1):
    """One value this field accepts and no edit check questions."""
    name, kind = f["name"], f["type"]
    if kind in forms.NUMERIC:
        lo, hi = f.get("min"), f.get("max")
        if name == "Year of birth":
            return BIRTH_YEAR
        if lo is not None and hi is not None:
            # A third of the way up: inside the range, and for blood pressure
            # it keeps diastolic (30..150 -> 70) below systolic (60..250 -> 123).
            v = lo + (hi - lo) / 3
        elif lo is not None:
            v = lo + 1
        elif hi is not None:
            v = hi - 1
        else:
            v = 10
        # Repeats differ slightly, as real triplicate readings do.
        v = v + (repeat - 1)
        return round(v) if kind == "integer" else round(float(v), 1)
    if kind == "choice":
        return (f.get("choices") or ["Yes"])[0]
    if kind == "boolean":
        return True
    if kind == "date":
        if name == "Consent date":
            return CONSENT_DATE
        if name == "Date of Birth":
            return f"{BIRTH_YEAR}-06-15"
        return VISIT_DATES.get(visit, DEFAULT_VISIT_DATE)
    return "None reported"


def clean_visit(draft: dict, visit: str, overrides: dict | None = None, skip: tuple[str, ...] = (),
                required_only: bool = False) -> list[dict]:
    """Readings for every field at a visit. `overrides` maps a field name, or
    (field name, repeat), to the value to send instead; a value of ... (the
    Ellipsis) leaves that slot out altogether."""
    overrides = overrides or {}
    visit_fields = forms.fields(draft, visit)
    derived = computed_by_server(visit_fields)
    out = []
    for f in visit_fields:
        if f["name"] in skip or f["name"] in derived or not f.get("collected", True):
            continue
        if required_only and not f["required"]:
            continue
        for n in range(1, max(1, f["repeats"]) + 1):
            value = overrides.get((f["name"], n), overrides.get(f["name"], plausible(f, visit, n)))
            if value is ...:
                continue
            out.append(reading(f["name"], value, n))
    return out


def clean_payload(draft: dict, protocol_id: int, subject: str, visit: str, overrides: dict | None = None,
                  skip: tuple[str, ...] = ()) -> dict:
    return payload(protocol_id, subject, visit, clean_visit(draft, visit, overrides, skip))


def out_of_range(f: dict, side: str = "above"):
    """A number just outside the field's range, which saves and raises EC-006."""
    if side == "above":
        assert f.get("max") is not None, f"{f['name']} has no maximum"
        v = f["max"] + 10
    else:
        assert f.get("min") is not None, f"{f['name']} has no minimum"
        v = f["min"] - 10
    return int(v) if f["type"] == "integer" else float(v)


WRONG_TYPE = {
    "integer": ["abc", "12.5", "1e999", "NaN", "--3", "twelve"],
    "decimal": ["abc", "1,5", "NaN", "inf", "-inf", "1.2.3"],
    "date": ["2026-13-01", "01/02/2026", "yesterday", "2026-02-30", "1850-01-01", "20260101x"],
    "boolean": ["maybe", "2", "yep!", "nope?"],
    "choice": ["__not_a_choice__", "", " "],
}
