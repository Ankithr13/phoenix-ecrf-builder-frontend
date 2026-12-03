"""What is captured from a study, and how it is made comparable.

Used by make_cases.py to write the snapshots and by the tests to read the
same things back from a fresh study. Everything that changes between runs
(timestamps, ids, timings) is removed or replaced here, in one place.
"""

import csv
import io
import json
import re

from ecrf_testkit import forms
from ecrf_testkit.clients import ok

LISTED_FORMS = ["Screening Assessments", "Baseline Assessments", "Week 4 Assessments", "Week 12 Assessments"]
_STAMP = re.compile(r"\d{4}-\d{2}-\d{2}(?:[ T]\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?: UTC)?)?")


def scrub(text: str) -> str:
    """Generation dates and times become <date>; visit dates entered as data are kept by the caller."""
    return _STAMP.sub("<date>", text)


def csv_text(header: list[str], rows: list[list]) -> str:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(header)
    w.writerows(rows)
    return buf.getvalue()


def json_text(value) -> str:
    return json.dumps(value, indent=1, sort_keys=True, ensure_ascii=False) + "\n"


def jsonl_text(rows: list[dict]) -> str:
    return "".join(json.dumps(r, sort_keys=True, ensure_ascii=False) + "\n" for r in rows)


def pdf_text(content: bytes) -> str:
    import pdfplumber
    with pdfplumber.open(io.BytesIO(content)) as pdf:
        pages = [(p.extract_text() or "") for p in pdf.pages]
    return scrub("\n".join(pages)).strip() + "\n"


def values(w) -> str:
    rows = sorted(w.rows(), key=lambda r: (r["subject"], forms.SAMPLE_VISITS.index(r["visit"]), r["field"], r["repeat"]))
    return csv_text(["site", "subject", "visit", "field", "repeat", "value", "status", "completion_status"],
                    [[r["site"], r["subject"], r["visit"], r["field"], r["repeat"], r["value"], r["status"],
                      r["completion_status"]] for r in rows])


def form(w) -> str:
    keep = ("name", "type", "required", "unit", "repeats", "choices", "min", "max", "cdash", "domain", "origin",
            "verdict", "status", "issue", "allow_not_done")
    return jsonl_text([{"visit": v, **{k: f.get(k) for k in keep}} for v, f in forms.walk(w.draft())])


def checks(w) -> str:
    names = {f["field_id"]: f"{v} / {f['name']}" for v, f in forms.walk(w.draft())}

    def named(value):
        if isinstance(value, str):
            return names.get(value, value)
        if isinstance(value, list):
            return [named(x) for x in value]
        if isinstance(value, dict):
            return {k: named(x) for k, x in value.items()}
        return value
    rows = ok(w.as_("data_manager").get(f"/api/protocols/{w.pid}/checks"), "checks")
    out = [{"code": r["code"], "form": r["form"], "type": r["type"], "severity": r["severity"], "owner": r["owner"],
            "message": r["message"], "fields": named(r["field_ids"]), "logic": named(r["logic"])} for r in rows]
    return jsonl_text(sorted(out, key=lambda r: (r["code"], r["form"] or "", json.dumps(r["fields"]))))


def page_status(w) -> str:
    body = ok(w.as_("data_manager").get(f"/api/dashboard/{w.pid}/page-status"), "page status")
    for site in body["sites"]:
        for subject in site["subjects"]:
            subject.pop("id", None)
    return json_text(body)


def listing(w, form_name: str) -> str:
    return w.as_("data_manager").get(f"/api/listing/{w.pid}/{form_name}/export").text.replace("\r\n", "\n")


def roles(w) -> str:
    from ecrf_testkit import accounts
    out = {}
    for key in accounts.ALL_KEYS:
        me = ok(w.as_(key).get("/api/auth/me"), "me")
        out[key] = {"role": me["role"], "org": me["org"]["code"], "permissions": me["permissions"]}
    return json_text(out)


def blank_crf(w) -> str:
    return pdf_text(w.as_("data_manager").get(f"/api/protocols/{w.pid}/pdf/blank").content)


def casebook(w, subject: str) -> str:
    from ecrf_testkit import dbtools
    ref = dbtools.subject_ref(w.pid, subject)
    return pdf_text(w.as_("data_manager").get(f"/api/subjects/{ref}/pdf").content)


def everything(w) -> dict[str, str]:
    """file name -> text, for a study in the `approved` stage."""
    out = {"values.csv": values(w), "form.jsonl": form(w), "edit_checks.jsonl": checks(w), "page_status.json": page_status(w),
           "roles.json": roles(w), "blank_crf.txt": blank_crf(w)}
    for name in LISTED_FORMS:
        out[f"listings/{name.lower().replace(' ', '_')}.csv"] = listing(w, name)
    for subject in w.subject_codes():
        out[f"casebooks/{subject}.txt"] = casebook(w, subject)
    return out
