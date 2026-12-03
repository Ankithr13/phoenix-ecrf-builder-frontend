"""One audit trail for a study, sealed so that tampering shows.

The application already keeps every change: value history, form edits,
queries, sign-offs. They live in separate tables. An auditor asks a
different question: "show me everything that happened to this study, in
order, and prove nobody edited the list afterwards".

`collect` reads those tables into one ordered list of events. `seal` gives
each event the SHA-256 of itself and of the event before it, so the last
hash depends on every event. `verify` recomputes the chain and says where
it first breaks: an event changed, removed, inserted or moved.

    python -m ecrf.audit export --protocol 1 --out trail.jsonl
    python -m ecrf.audit verify trail.jsonl

It only reads the database. No route calls it. The seal detects changes to
an exported file; it does not stop someone with database access rewriting
history before the export, which is what database permissions are for.
"""

import argparse
import hashlib
import json
import sys
from datetime import datetime

GENESIS = "0" * 64
FIELDS = ("seq", "at", "actor", "kind", "subject", "visit", "detail")


def canonical(event: dict) -> str:
    """The exact text that is hashed: the event's own fields, keys sorted,
    no spaces. Anything else in the dict (the hashes) is left out."""
    return json.dumps({k: event.get(k) for k in FIELDS}, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def digest(previous: str, event: dict) -> str:
    return hashlib.sha256((previous + "\n" + canonical(event)).encode("utf-8")).hexdigest()


def seal(events: list[dict]) -> list[dict]:
    """A copy of `events` numbered from 1, each with `prev_hash` and `hash`."""
    out, previous = [], GENESIS
    for n, e in enumerate(events, 1):
        row = {k: e.get(k) for k in FIELDS}
        row["seq"] = n
        row["prev_hash"] = previous
        row["hash"] = previous = digest(previous, row)
        out.append(row)
    return out


def verify(records: list[dict]) -> dict:
    """{"ok": bool, "count": n, "head": last hash, "broken_at": seq or None, "reason": str or None}."""
    previous = GENESIS
    for n, r in enumerate(records, 1):
        if r.get("seq") != n:
            return _broken(n, len(records), f"expected event {n}, found {r.get('seq')!r}: an event was removed, added or moved")
        if r.get("prev_hash") != previous:
            return _broken(n, len(records), "does not follow the event before it")
        if r.get("hash") != digest(previous, r):
            return _broken(n, len(records), "its contents do not match its hash")
        previous = r["hash"]
    return {"ok": True, "count": len(records), "head": previous, "broken_at": None, "reason": None}


def _broken(seq: int, count: int, reason: str) -> dict:
    return {"ok": False, "count": count, "head": None, "broken_at": seq, "reason": f"event {seq} {reason}"}


def _iso(at: datetime | None) -> str | None:
    return None if at is None else at.replace(microsecond=0).isoformat()


def _event(at, actor, kind, detail, subject=None, visit=None) -> dict:
    return {"at": _iso(at), "actor": actor, "kind": kind, "subject": subject, "visit": visit, "detail": detail,
            "_order": at or datetime.min}


def collect(session, protocol_id: int) -> list[dict]:
    """Every recorded event of a study, oldest first. Events at the same
    second keep a fixed order (by kind, then by their row id), so the same
    database always gives the same list."""
    from sqlalchemy import select

    from ecrf.storage.models import (
        FormFieldHistory,
        Observation,
        ObservationHistory,
        Protocol,
        Query,
        Signoff,
        Subject,
    )
    if session.get(Protocol, protocol_id) is None:
        raise LookupError(f"no study with id {protocol_id}")
    subjects = {s.id: s.code for s in session.scalars(select(Subject).where(Subject.protocol_id == protocol_id))}
    observations = {o.id: o for o in session.scalars(select(Observation).where(Observation.protocol_id == protocol_id))}
    events: list[tuple] = []

    def add(rank, row_id, e):
        events.append((e.pop("_order"), rank, row_id, e))

    for h in session.scalars(select(FormFieldHistory).where(FormFieldHistory.protocol_id == protocol_id)):
        add(0, h.id, _event(h.at, h.by, "form.edit", {"version": h.version, "field": getattr(h, "field_name", None) or h.field_id,
                                                      "attribute": h.attribute, "old": h.old_value, "new": h.new_value,
                                                      "reason": getattr(h, "reason", None)}))
    for o in observations.values():
        add(1, o.id, _event(o.entered_at, o.entered_by, "value.entered", {"field": o.field_name, "repeat": o.repeat_num},
                            o.subject_id, o.visit))
        if o.approved_at is not None:
            add(4, o.id, _event(o.approved_at, o.approved_by, "value.approved", {"field": o.field_name, "repeat": o.repeat_num},
                                o.subject_id, o.visit))
    for h in session.scalars(select(ObservationHistory).where(ObservationHistory.observation_id.in_(list(observations) or [0]))):
        o = observations[h.observation_id]
        add(2, h.id, _event(h.changed_at, h.changed_by, "value.changed",
                            {"field": o.field_name, "repeat": o.repeat_num, "old": h.old_value, "new": h.new_value,
                             "reason": h.reason}, o.subject_id, o.visit))
    for q in session.scalars(select(Query).where(Query.protocol_id == protocol_id)):
        subject = subjects.get(q.subject_ref)
        add(3, q.id, _event(q.raised_at, q.raised_by, "query.raised", {"query": q.id, "text": q.text}, subject, q.visit))
        if q.answered_at is not None:
            add(3, q.id, _event(q.answered_at, q.answered_by, "query.answered", {"query": q.id, "text": q.answer_text}, subject, q.visit))
        if q.closed_at is not None:
            add(3, q.id, _event(q.closed_at, q.closed_by, "query.closed", {"query": q.id, "reason": q.close_reason}, subject, q.visit))
        if getattr(q, "cancelled_at", None) is not None:
            add(3, q.id, _event(q.cancelled_at, getattr(q, "cancelled_by", None) or q.raised_by, "query.cancelled",
                                {"query": q.id, "reason": getattr(q, "cancel_reason", None)}, subject, q.visit))
    for g in session.scalars(select(Signoff).where(Signoff.protocol_id == protocol_id)):
        subject = subjects.get(g.subject_ref)
        add(5, g.id, _event(g.signed_at, g.signed_by, "visit.signed", {"meaning": g.meaning}, subject, g.visit))
        if g.invalidated_at is not None:
            add(5, g.id, _event(g.invalidated_at, "system", "signature.undone", {"signed_by": g.signed_by}, subject, g.visit))
    events.sort(key=lambda t: (t[0].replace(microsecond=0), t[1], t[2], t[3]["kind"]))
    return [e for _, _, _, e in events]


def dumps(records: list[dict]) -> str:
    return "".join(json.dumps(r, sort_keys=True, ensure_ascii=False) + "\n" for r in records)


def loads(text: str) -> list[dict]:
    return [json.loads(line) for line in text.splitlines() if line.strip()]


def summary(records: list[dict]) -> dict:
    kinds: dict[str, int] = {}
    for r in records:
        kinds[r["kind"]] = kinds.get(r["kind"], 0) + 1
    return {"events": len(records), "by_kind": dict(sorted(kinds.items())), "first": records[0]["at"] if records else None,
            "last": records[-1]["at"] if records else None, "head": records[-1]["hash"] if records else GENESIS}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m ecrf.audit", description="Export or verify a sealed audit trail.")
    sub = parser.add_subparsers(dest="command", required=True)
    export = sub.add_parser("export")
    export.add_argument("--protocol", type=int, required=True)
    export.add_argument("--out", help="file to write (default: standard output)")
    check = sub.add_parser("verify")
    check.add_argument("file")
    args = parser.parse_args(argv)
    if args.command == "verify":
        try:
            with open(args.file, encoding="utf-8") as f:
                records = loads(f.read())
        except (OSError, ValueError) as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
        result = verify(records)
        print(json.dumps(result))
        return 0 if result["ok"] else 1
    from ecrf.storage import db
    try:
        with db.session() as s:
            records = seal(collect(s, args.protocol))
    except LookupError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    text = dumps(records)
    if args.out:
        with open(args.out, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        print(json.dumps(summary(records)))
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
