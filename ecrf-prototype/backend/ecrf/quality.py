"""Data-quality tools that read a study and report; none of them changes it.

Three things a data manager otherwise does by eye:

* `scan_text` / `scan_study`: look for personal identifiers typed into
  free-text fields and query messages (an email address, a phone number, a
  full date of birth, a medical record number, a titled name). The project
  rule is that no real patient data enters the system; free text is where
  it leaks in.
* `aging`: how long each live query has been waiting, in the usual buckets.
* `validate_import`: check a CSV of values against the locked form before
  anyone tries to load it: unknown visits and fields, wrong types, values
  out of range, repeats the form does not have, the same value twice.

A library and a command-line tool. No route calls it.

    python -m ecrf.quality phi   --protocol 1
    python -m ecrf.quality aging --protocol 1
    python -m ecrf.quality check-import values.csv --protocol 1

The identifier patterns favour not missing something over never raising a
false alarm: a finding is a prompt for a person to look, not a verdict.
"""

import argparse
import csv
import json
import re
import sys
from dataclasses import asdict, dataclass
from datetime import date, datetime

from ecrf.schema import DraftECRF, FieldDef

_MONTH = r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
PATTERNS: dict[str, re.Pattern] = {
    "email": re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+\b"),
    "phone": re.compile(r"(?<![\w.])(?:\+?\d{1,3}[ .-]?)?(?:\(\d{3}\)|\d{3})[ .-]\d{3}[ .-]\d{4}(?!\d)"),
    "national_id": re.compile(r"(?<!\d)\d{3}-\d{2}-\d{4}(?!\d)"),
    "record_number": re.compile(r"\b(?:MRN|medical record(?: number| no\.?)?|hospital (?:number|no\.?)|NHS(?: number| no\.?)?)[ :#]*[A-Z0-9-]{5,}\b", re.IGNORECASE),
    "date_of_birth": re.compile(r"\b(?:DOB|d\.o\.b\.?|date of birth|born(?: on)?)[ :]*(?:\d{1,2}[/.-]\d{1,2}[/.-]\d{2,4}|\d{4}-\d{2}-\d{2}|\d{1,2} " + _MONTH + r" \d{4})", re.IGNORECASE),
    "titled_name": re.compile(r"\b(?:Mr|Mrs|Ms|Miss|Mx)\.? [A-Z][a-z]+(?: [A-Z][a-z]+)?\b"),
    "address": re.compile(r"\b\d{1,5} [A-Z][a-z]+(?: [A-Z][a-z]+)? (?:Street|St|Road|Rd|Avenue|Ave|Lane|Ln|Drive|Dr|Boulevard|Blvd|Way|Court|Ct)\b\.?"),
}
AGE_BUCKETS = (("0-7 days", 0, 7), ("8-14 days", 8, 14), ("15-30 days", 15, 30), ("over 30 days", 31, 10**9))
IMPORT_COLUMNS = ("subject", "visit", "field", "repeat", "value")


@dataclass(frozen=True)
class Finding:
    kind: str
    text: str          # the matched fragment
    start: int
    where: str = ""    # filled in by scan_study: what was scanned


def scan_text(text: str | None, where: str = "") -> list[Finding]:
    """Every identifier-like fragment in `text`, in order of position."""
    if not text:
        return []
    found = []
    for kind, pattern in PATTERNS.items():
        for m in pattern.finditer(text):
            found.append(Finding(kind, m.group(0), m.start(), where))
    # A national id also looks like part of a phone number; keep the more specific.
    ids = {(f.start, f.start + len(f.text)) for f in found if f.kind == "national_id"}
    found = [f for f in found if f.kind != "phone" or not any(a <= f.start < b for a, b in ids)]
    return sorted(found, key=lambda f: (f.start, f.kind))


def redact(text: str) -> str:
    """`text` with each finding replaced by its kind in brackets."""
    out, last = [], 0
    for f in scan_text(text):
        if f.start < last:
            continue
        out += [text[last:f.start], f"[{f.kind}]"]
        last = f.start + len(f.text)
    return "".join(out) + text[last:]


def bucket(days: int) -> str:
    for name, lo, hi in AGE_BUCKETS:
        if lo <= days <= hi:
            return name
    return AGE_BUCKETS[0][0]     # raised "in the future" by a clock difference: treat as new


def aging(queries: list[dict], today: date) -> dict:
    """Live queries by how long they have waited. Each query is a dict with
    `status`, `raised_at` (date or datetime), and optionally `site`."""
    counts = {name: 0 for name, _, _ in AGE_BUCKETS}
    by_site: dict[str, dict[str, int]] = {}
    oldest, live = None, 0
    for q in queries:
        if q.get("status") not in ("open", "answered"):
            continue
        raised = q["raised_at"].date() if isinstance(q["raised_at"], datetime) else q["raised_at"]
        days = max((today - raised).days, 0)
        name = bucket(days)
        counts[name] += 1
        live += 1
        site = q.get("site") or "unassigned"
        by_site.setdefault(site, {n: 0 for n, _, _ in AGE_BUCKETS})[name] += 1
        oldest = days if oldest is None else max(oldest, days)
    return {"live": live, "buckets": counts, "by_site": dict(sorted(by_site.items())), "oldest_days": oldest}


# ----------------------------------------------------------- import check

@dataclass(frozen=True)
class Problem:
    line: int
    severity: str      # "error" stops a load, "warning" would raise a query
    code: str
    message: str


def _check_value(field: FieldDef, raw: str) -> str | None:
    """What the value cannot be. The same rules the API applies on entry."""
    if raw == "":
        return None
    if field.type in ("integer", "decimal"):
        try:
            x = float(raw)
        except ValueError:
            return "must be a number"
        if x != x or x in (float("inf"), float("-inf")):
            return "must be a number"
        if field.type == "integer" and x != int(x):
            return "must be a whole number"
    if field.type == "choice" and field.choices and raw not in field.choices:
        return f"must be one of: {', '.join(field.choices)}"
    if field.type == "boolean" and raw.strip().lower() not in ("true", "yes", "1", "y", "false", "no", "0", "n"):
        return "must be yes or no"
    if field.type == "date":
        try:
            date.fromisoformat(raw)
        except ValueError:
            return "must be a date, YYYY-MM-DD"
    return None


def validate_import(text: str, draft: DraftECRF, known_subjects: set[str] | None = None) -> list[Problem]:
    """Problems in a CSV with the columns subject, visit, field, repeat, value.
    Line numbers count the header as line 1."""
    reader = csv.DictReader(text.splitlines())
    header = [h.strip().lower() for h in (reader.fieldnames or [])]
    missing = [c for c in IMPORT_COLUMNS if c not in header]
    if missing:
        return [Problem(1, "error", "columns", f"missing column(s): {', '.join(missing)}")]
    fields = {(form.visit, f.name): f for form in draft.forms for f in form.fields if f.status != "rejected" and f.collected}
    visits = {form.visit for form in draft.forms}
    problems: list[Problem] = []
    seen: dict[tuple, int] = {}

    def add(line, severity, code, message):
        problems.append(Problem(line, severity, code, message))

    for line, raw_row in enumerate(reader, 2):
        row = {(k or "").strip().lower(): (v or "").strip() for k, v in raw_row.items()}
        subject, visit, name, value = row["subject"], row["visit"], row["field"], row["value"]
        if not subject:
            add(line, "error", "subject", "no subject")
        elif known_subjects is not None and subject not in known_subjects:
            add(line, "error", "subject", f"unknown subject {subject}")
        try:
            repeat = int(row["repeat"] or "1")
        except ValueError:
            add(line, "error", "repeat", f"repeat must be a whole number, not {row['repeat']!r}")
            continue
        if visit not in visits:
            add(line, "error", "visit", f"unknown visit {visit!r}")
            continue
        field = fields.get((visit, name))
        if field is None:
            add(line, "error", "field", f"{name!r} is not a field at {visit}")
            continue
        if not 1 <= repeat <= max(1, field.repeats):
            add(line, "error", "repeat", f"{name} has {field.repeats} reading(s) at {visit}; repeat {repeat} does not exist")
        key = (subject, visit, name, repeat)
        if key in seen:
            add(line, "error", "duplicate", f"the same value as line {seen[key]}")
        else:
            seen[key] = line
        wrong = _check_value(field, value)
        if wrong:
            add(line, "error", "format", f"{name} {wrong}")
            continue
        if value == "":
            if field.required:
                add(line, "warning", "missing", f"{name} is required and blank")
            continue
        if field.type in ("integer", "decimal"):
            x = float(value)
            if (field.min is not None and x < field.min) or (field.max is not None and x > field.max):
                lo = "…" if field.min is None else f"{field.min:g}"
                hi = "…" if field.max is None else f"{field.max:g}"
                add(line, "warning", "range", f"{name} {x:g} is outside {lo} to {hi}")
        if field.type == "text":
            for f in scan_text(value):
                add(line, "warning", "identifier", f"{name} may contain a personal identifier ({f.kind})")
    return problems


def summarise(problems: list[Problem]) -> dict:
    by_code: dict[str, int] = {}
    for p in problems:
        by_code[p.code] = by_code.get(p.code, 0) + 1
    errors = sum(p.severity == "error" for p in problems)
    return {"errors": errors, "warnings": len(problems) - errors, "by_code": dict(sorted(by_code.items())),
            "loadable": errors == 0}


# ---------------------------------------------------------------- database

def scan_study(session, protocol_id: int) -> list[Finding]:
    """Identifier-like text in a study's free-text values and query messages."""
    from sqlalchemy import select

    from ecrf.storage.models import Observation, Query
    found: list[Finding] = []
    for o in session.scalars(select(Observation).where(Observation.protocol_id == protocol_id,
                                                       Observation.value_text.is_not(None)).order_by(Observation.id)):
        where = f"{o.subject_id} / {o.visit} / {o.field_name}"
        found += scan_text(o.value_text, where)
        found += scan_text(o.completion_reason, where + " (reason)")
    for q in session.scalars(select(Query).where(Query.protocol_id == protocol_id).order_by(Query.id)):
        for label, text in (("text", q.text), ("answer", q.answer_text), ("close reason", q.close_reason)):
            found += scan_text(text, f"query {q.id} {label}")
    return found


def study_aging(session, protocol_id: int, today: date) -> dict:
    from sqlalchemy import select

    from ecrf.storage.models import Organisation, Query
    sites = dict(session.execute(select(Organisation.id, Organisation.code)).all())
    rows = [{"status": q.status, "raised_at": q.raised_at, "site": sites.get(q.site_org_id)}
            for q in session.scalars(select(Query).where(Query.protocol_id == protocol_id))]
    return aging(rows, today)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m ecrf.quality", description="Read-only data-quality reports.")
    parser.add_argument("command", choices=["phi", "aging", "check-import"])
    parser.add_argument("file", nargs="?", help="check-import: the CSV to check")
    parser.add_argument("--protocol", type=int, required=True)
    parser.add_argument("--today", help="aging: the date to count from, YYYY-MM-DD (default: today)")
    args = parser.parse_args(argv)
    from ecrf.storage import db
    with db.session() as s:
        if args.command == "phi":
            found = scan_study(s, args.protocol)
            for f in found:
                print(f"{f.where}: {f.kind}: {f.text}")
            print(f"{len(found)} possible identifier(s)")
            return 3 if found else 0
        if args.command == "aging":
            today = date.fromisoformat(args.today) if args.today else date.today()
            print(json.dumps(study_aging(s, args.protocol, today), indent=2))
            return 0
        if not args.file:
            print("error: check-import needs a file", file=sys.stderr)
            return 2
        version = db.locked_version(s, args.protocol)
        if version is None:
            print("error: the form is not locked", file=sys.stderr)
            return 1
        from sqlalchemy import select

        from ecrf.storage.models import Subject
        subjects = set(s.scalars(select(Subject.code).where(Subject.protocol_id == args.protocol)))
        with open(args.file, encoding="utf-8", newline="") as f:
            problems = validate_import(f.read(), DraftECRF.model_validate(version.content), subjects)
    for p in problems:
        print(f"line {p.line}: {p.severity}: {p.message}")
    print(json.dumps(summarise(problems)))
    return 0 if summarise(problems)["loadable"] else 3


def as_dicts(items) -> list[dict]:
    return [asdict(i) for i in items]


if __name__ == "__main__":
    raise SystemExit(main())
