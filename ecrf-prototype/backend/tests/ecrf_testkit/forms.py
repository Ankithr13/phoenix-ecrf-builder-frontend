"""Finding things in a form, as the API returns it (plain dicts).

The sample study, PHX-401-201, has these visits in order:

    Foundation, Screening, Day 1, Week 4, Week 12, Early Termination

Foundation and each visit's "Visit date" are put there by code; the rest
were proposed by the (recorded) model and passed the quote check."""

from collections.abc import Iterator

SAMPLE_VISITS = ("Foundation", "Screening", "Day 1", "Week 4", "Week 12", "Early Termination")
SAMPLE_MODEL_VISITS = SAMPLE_VISITS[1:]
FOUNDATION = "Foundation"
VISIT_DATE = "Visit date"
SBP = "Systolic Blood Pressure"
DBP = "Diastolic Blood Pressure"
WEIGHT = "Weight"
HEIGHT = "Height"
BMI = "BMI"

NUMERIC = ("integer", "decimal")


def visits(draft: dict) -> list[str]:
    return [f["visit"] for f in draft["forms"]]


def form(draft: dict, visit: str) -> dict:
    for f in draft["forms"]:
        if f["visit"] == visit:
            return f
    raise KeyError(f"no visit {visit!r} in this form; it has {visits(draft)}")


def fields(draft: dict, visit: str) -> list[dict]:
    return form(draft, visit)["fields"]


def field(draft: dict, visit: str, name: str) -> dict:
    for f in fields(draft, visit):
        if f["name"] == name:
            return f
    raise KeyError(f"no field {name!r} at {visit!r}")


def field_id(draft: dict, visit: str, name: str) -> str:
    return field(draft, visit, name)["field_id"]


def by_id(draft: dict, field_id_: str) -> tuple[str, dict]:
    for visit, f in walk(draft):
        if f["field_id"] == field_id_:
            return visit, f
    raise KeyError(field_id_)


def walk(draft: dict) -> Iterator[tuple[str, dict]]:
    """Every (visit, field) in form order."""
    for f in draft["forms"]:
        for x in f["fields"]:
            yield f["visit"], x


def names(draft: dict, visit: str) -> list[str]:
    return [f["name"] for f in fields(draft, visit)]


def of_type(draft: dict, *types: str) -> list[tuple[str, dict]]:
    return [(v, f) for v, f in walk(draft) if f["type"] in types]


def with_range(draft: dict) -> list[tuple[str, dict]]:
    return [(v, f) for v, f in walk(draft) if f["type"] in NUMERIC and (f["min"] is not None or f["max"] is not None)]


def model_fields(draft: dict) -> list[tuple[str, dict]]:
    return [(v, f) for v, f in walk(draft) if f["origin"] == "model"]


def foundation_fields(draft: dict) -> list[tuple[str, dict]]:
    return [(v, f) for v, f in walk(draft) if f["origin"] == "foundation"]


def count(draft: dict) -> int:
    return sum(len(f["fields"]) for f in draft["forms"])


def slots(draft: dict, visit: str) -> list[tuple[str, int]]:
    """Every (field name, repeat number) a complete visit holds."""
    return [(f["name"], n) for f in fields(draft, visit) for n in range(1, max(1, f["repeats"]) + 1)]


def expected_pages(draft: dict) -> int:
    """One page per visit, per patient, as Page status counts them."""
    return len(draft["forms"])
