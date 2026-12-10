"""Standard exports of a study: CDISC ODM-XML and SDTM-style datasets.

Sponsors hand data to statisticians and regulators in CDISC formats. This
module writes a locked study in two of them:

* ODM-XML 1.3.2: the form definition (events, forms, items, code lists,
  units) and the entered values, in one document;
* SDTM-style findings datasets: one long table per domain (VS, LB, EG,
  ...), one row per result, with the standard variable names.

It only reads. It is a library and a command-line tool; no route calls it,
so adding it changes nothing in the running application.

    python -m ecrf.export odm  --protocol 1 --out study.xml
    python -m ecrf.export sdtm --protocol 1 --out-dir sdtm/
    python -m ecrf.export odm  --protocol 1 --status submitted,approved

By default only approved values are exported, as the statistics do. The
writers are pure functions over plain data (`build_odm`, `build_sdtm`), so
they can be tested without a database; `load` is the one function that
touches it.

Scope, stated plainly: this is a faithful structural export for a
prototype, not a validated submission package. The SDTM tables carry the
core identifying and result variables only.
"""

import argparse
import csv
import io
import re
import sys
from dataclasses import dataclass
from xml.etree import ElementTree as ET

from ecrf.csvsafe import safe_cell
from ecrf.schema import DraftECRF, FieldDef

ODM_NS = "http://www.cdisc.org/ns/odm/v1.3"
ODM_TYPES = {"integer": "integer", "decimal": "float", "text": "text", "date": "date", "choice": "text",
             "boolean": "boolean"}
DEFAULT_STATUSES = ("approved",)
SDTM_COLUMNS = ["STUDYID", "DOMAIN", "USUBJID", "SEQ", "TESTCD", "TEST", "ORRES", "ORRESU", "STRESN", "STAT",
                "REASND", "VISITNUM", "VISIT", "REPNUM"]


@dataclass(frozen=True)
class Value:
    """One entered value, as the exports need it."""
    subject: str
    site: str
    visit: str
    field_name: str
    repeat: int = 1
    num: float | None = None
    text: str | None = None
    completion: str = "value"
    reason: str | None = None
    status: str = "approved"


# Symbols that carry meaning in a unit and would otherwise all collapse to nothing.
_SYMBOLS = {"%": "pct", "°": "deg", "^": "pow", "µ": "u", "/": "per"}


def oid(prefix: str, *parts: str) -> str:
    """An ODM object identifier: letters, digits, dots and underscores."""
    def clean(part: str) -> str:
        for symbol, word in _SYMBOLS.items():
            part = part.replace(symbol, f" {word} ")
        return re.sub(r"[^A-Za-z0-9]+", "_", part).strip("_").upper() or "X"
    return f"{prefix}.{'.'.join(clean(p) for p in parts)}"


def shown(v: Value, field: FieldDef | None) -> str | None:
    """The value as text. Whole numbers lose their trailing .0; a yes/no
    field reads Y or N."""
    if v.completion != "value":
        return None
    if v.num is not None:
        return str(int(v.num)) if float(v.num).is_integer() and (field is None or field.type != "decimal") else f"{v.num:g}"
    if v.text is None:
        return None
    if field is not None and field.type == "boolean":
        return {"true": "Y", "yes": "Y", "1": "Y", "y": "Y", "false": "N", "no": "N", "0": "N", "n": "N"}.get(
            v.text.strip().lower(), v.text)
    return v.text


def _fields(draft: DraftECRF) -> dict[tuple[str, str], FieldDef]:
    return {(form.visit, f.name): f for form in draft.forms for f in form.fields
            if f.status != "rejected" and f.collected}


# ------------------------------------------------------------------- ODM

def build_odm(study_name: str, study_oid: str, draft: DraftECRF, values: list[Value], created: str,
              file_oid: str | None = None) -> ET.Element:
    """The ODM document as an element tree. `created` is an ISO timestamp,
    passed in so the output is reproducible."""
    root = ET.Element("ODM", {"xmlns": ODM_NS, "ODMVersion": "1.3.2", "FileType": "Snapshot",
                              "FileOID": file_oid or oid("FILE", study_oid, created), "CreationDateTime": created,
                              "Granularity": "All", "SourceSystem": "eCRF Builder prototype"})
    study = ET.SubElement(root, "Study", {"OID": study_oid})
    gv = ET.SubElement(study, "GlobalVariables")
    ET.SubElement(gv, "StudyName").text = study_name
    ET.SubElement(gv, "StudyDescription").text = "Synthetic data. Structural export from the eCRF Builder prototype."
    ET.SubElement(gv, "ProtocolName").text = study_name

    fields = _fields(draft)
    units = sorted({f.unit for f in fields.values() if f.unit})
    if units:
        basic = ET.SubElement(study, "BasicDefinitions")
        for u in units:
            mu = ET.SubElement(basic, "MeasurementUnit", {"OID": oid("MU", u), "Name": u})
            ET.SubElement(ET.SubElement(mu, "Symbol"), "TranslatedText").text = u

    mdv = ET.SubElement(study, "MetaDataVersion", {"OID": oid("MDV", str(draft.version)),
                                                   "Name": f"Form version {draft.version}"})
    protocol = ET.SubElement(mdv, "Protocol")
    live_forms = [form for form in draft.forms if any((form.visit, f.name) in fields for f in form.fields)]
    for n, form in enumerate(live_forms, 1):
        ET.SubElement(protocol, "StudyEventRef", {"StudyEventOID": oid("SE", form.visit), "OrderNumber": str(n),
                                                  "Mandatory": "Yes"})
    for form in live_forms:
        sed = ET.SubElement(mdv, "StudyEventDef", {"OID": oid("SE", form.visit), "Name": form.visit, "Repeating": "No",
                                                   "Type": "Scheduled"})
        ET.SubElement(sed, "FormRef", {"FormOID": oid("F", form.visit), "Mandatory": "Yes"})
    for form in live_forms:
        fd = ET.SubElement(mdv, "FormDef", {"OID": oid("F", form.visit), "Name": f"{form.visit} {form.form}".strip(),
                                            "Repeating": "No"})
        ET.SubElement(fd, "ItemGroupRef", {"ItemGroupOID": oid("IG", form.visit), "Mandatory": "Yes"})
    for form in live_forms:
        kept = [f for f in form.fields if (form.visit, f.name) in fields]
        repeating = any(f.repeats > 1 for f in kept)
        ig = ET.SubElement(mdv, "ItemGroupDef", {"OID": oid("IG", form.visit), "Name": form.visit,
                                                 "Repeating": "Yes" if repeating else "No"})
        for n, f in enumerate(kept, 1):
            ET.SubElement(ig, "ItemRef", {"ItemOID": oid("I", form.visit, f.name), "OrderNumber": str(n),
                                          "Mandatory": "Yes" if f.required else "No"})
    codelists: dict[tuple[str, ...], str] = {}
    for form in live_forms:
        for f in form.fields:
            if (form.visit, f.name) not in fields:
                continue
            attrs = {"OID": oid("I", form.visit, f.name), "Name": f.name, "DataType": ODM_TYPES[f.type]}
            if f.cdash:
                attrs["SDSVarName"] = f.cdash.split("/")[-1][:8]
            item = ET.SubElement(mdv, "ItemDef", attrs)
            ET.SubElement(ET.SubElement(item, "Question"), "TranslatedText").text = f.name
            if f.unit:
                ET.SubElement(item, "MeasurementUnitRef", {"MeasurementUnitOID": oid("MU", f.unit)})
            for comparator, bound in (("GE", f.min), ("LE", f.max)):
                if bound is not None and f.type in ("integer", "decimal"):
                    rc = ET.SubElement(item, "RangeCheck", {"Comparator": comparator, "SoftHard": "Soft"})
                    ET.SubElement(rc, "CheckValue").text = f"{bound:g}"
            if f.type == "choice" and f.choices:
                key = tuple(f.choices)
                if key not in codelists:
                    wanted = oid("CL", f.name)
                    taken = set(codelists.values())
                    codelists[key] = wanted if wanted not in taken else oid("CL", f.name, str(len(codelists) + 1))
                ET.SubElement(item, "CodeListRef", {"CodeListOID": codelists[key]})
    for choices, cl_oid in codelists.items():
        cl = ET.SubElement(mdv, "CodeList", {"OID": cl_oid, "Name": cl_oid.split(".", 1)[1], "DataType": "text"})
        for c in choices:
            cli = ET.SubElement(cl, "CodeListItem", {"CodedValue": c})
            ET.SubElement(ET.SubElement(cli, "Decode"), "TranslatedText").text = c

    clinical = ET.SubElement(root, "ClinicalData", {"StudyOID": study_oid, "MetaDataVersionOID": mdv.get("OID")})
    order = {form.visit: n for n, form in enumerate(draft.forms)}
    field_order = {(form.visit, f.name): n for form in draft.forms for n, f in enumerate(form.fields)}
    usable = [v for v in values if (v.visit, v.field_name) in fields]
    by_subject: dict[str, list[Value]] = {}
    for v in usable:
        by_subject.setdefault(v.subject, []).append(v)
    for subject in sorted(by_subject):
        mine = by_subject[subject]
        sd = ET.SubElement(clinical, "SubjectData", {"SubjectKey": subject})
        ET.SubElement(sd, "SiteRef", {"LocationOID": oid("LOC", mine[0].site)})
        for visit in sorted({v.visit for v in mine}, key=order.get):
            sed = ET.SubElement(sd, "StudyEventData", {"StudyEventOID": oid("SE", visit)})
            fd = ET.SubElement(sed, "FormData", {"FormOID": oid("F", visit)})
            at_visit = [v for v in mine if v.visit == visit]
            for repeat in sorted({v.repeat for v in at_visit}):
                igd = ET.SubElement(fd, "ItemGroupData", {"ItemGroupOID": oid("IG", visit),
                                                          "ItemGroupRepeatKey": str(repeat)})
                for v in sorted((x for x in at_visit if x.repeat == repeat),
                                key=lambda x: field_order[(x.visit, x.field_name)]):
                    attrs = {"ItemOID": oid("I", visit, v.field_name)}
                    text = shown(v, fields[(visit, v.field_name)])
                    if text is None:
                        attrs["IsNull"] = "Yes"
                    else:
                        attrs["Value"] = text
                    ET.SubElement(igd, "ItemData", attrs)
    return root


def to_xml(root: ET.Element) -> str:
    ET.indent(root, space="  ")
    return '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(root, encoding="unicode") + "\n"


# ------------------------------------------------------------------ SDTM

def build_sdtm(study_id: str, draft: DraftECRF, values: list[Value]) -> dict[str, list[dict]]:
    """domain -> rows. Only fields the CDASH library placed in a domain are
    exported; a field with no domain belongs to no dataset."""
    fields = _fields(draft)
    visitnum = {form.visit: n for n, form in enumerate(draft.forms, 1)}
    field_order = {(form.visit, f.name): n for form in draft.forms for n, f in enumerate(form.fields)}
    out: dict[str, list[dict]] = {}
    seq: dict[tuple[str, str], int] = {}
    ordered = sorted((v for v in values if (v.visit, v.field_name) in fields),
                     key=lambda v: (v.subject, visitnum[v.visit], field_order[(v.visit, v.field_name)], v.repeat))
    for v in ordered:
        f = fields[(v.visit, v.field_name)]
        if not f.domain:
            continue
        key = (f.domain, v.subject)
        seq[key] = seq.get(key, 0) + 1
        done = v.completion == "value"
        out.setdefault(f.domain, []).append({
            "STUDYID": study_id, "DOMAIN": f.domain, "USUBJID": f"{study_id}-{v.subject}", "SEQ": seq[key],
            "TESTCD": (f.cdash or re.sub(r"[^A-Za-z0-9]", "", f.name)).split("/")[-1].upper()[:8], "TEST": f.name,
            "ORRES": shown(v, f) or "", "ORRESU": (f.unit or "") if done else "",
            "STRESN": f"{v.num:g}" if done and v.num is not None else "",
            "STAT": "" if done else "NOT DONE", "REASND": "" if done else (v.reason or v.completion.replace("_", " ").upper()),
            "VISITNUM": visitnum[v.visit], "VISIT": v.visit, "REPNUM": v.repeat})
    return dict(sorted(out.items()))


def to_csv(rows: list[dict]) -> str:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=SDTM_COLUMNS, lineterminator="\n")
    w.writeheader()
    # The same escaping as the listing export: a value a site typed must not
    # run as a formula when the table is opened in a spreadsheet.
    w.writerows({k: safe_cell(v) for k, v in row.items()} for row in rows)
    return buf.getvalue()


# -------------------------------------------------------------- database

def load(session, protocol_id: int, statuses: tuple[str, ...] = DEFAULT_STATUSES):
    """(study name, locked draft, values) for a study. Raises LookupError
    when the study does not exist or its form is not locked."""
    from sqlalchemy import select

    from ecrf.storage import db
    from ecrf.storage.models import Observation, Organisation, Protocol, Subject
    protocol = session.get(Protocol, protocol_id)
    if protocol is None:
        raise LookupError(f"no study with id {protocol_id}")
    version = db.locked_version(session, protocol_id)
    if version is None:
        raise LookupError("the form is not locked, so there is nothing to export")
    draft = DraftECRF.model_validate(version.content)
    site_of = dict(session.execute(
        select(Subject.code, Organisation.code).join(Organisation, Organisation.id == Subject.site_org_id)
        .where(Subject.protocol_id == protocol_id)).all())
    rows = session.scalars(select(Observation).where(Observation.protocol_id == protocol_id,
                                                     Observation.status.in_(statuses)).order_by(Observation.id))
    values = [Value(subject=o.subject_id, site=site_of.get(o.subject_id, "UNKNOWN"), visit=o.visit,
                    field_name=o.field_name, repeat=o.repeat_num, num=o.value_num, text=o.value_text,
                    completion=o.completion_status, reason=o.completion_reason, status=o.status) for o in rows]
    return protocol.name, draft, values


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m ecrf.export", description="Export a locked study.")
    parser.add_argument("format", choices=["odm", "sdtm"])
    parser.add_argument("--protocol", type=int, required=True, help="the study's id")
    parser.add_argument("--out", help="odm: file to write (default: standard output)")
    parser.add_argument("--out-dir", help="sdtm: folder for one CSV per domain")
    parser.add_argument("--status", default=",".join(DEFAULT_STATUSES),
                        help="comma-separated value statuses to include (default: approved)")
    parser.add_argument("--created", help="creation timestamp to write, for a reproducible file")
    args = parser.parse_args(argv)
    from pathlib import Path

    from ecrf.storage import db
    statuses = tuple(s.strip() for s in args.status.split(",") if s.strip())
    try:
        with db.session() as s:
            name, draft, values = load(s, args.protocol, statuses)
    except LookupError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    study_oid = oid("S", str(args.protocol))
    if args.format == "odm":
        from datetime import UTC, datetime
        created = args.created or datetime.now(UTC).replace(microsecond=0, tzinfo=None).isoformat()
        text = to_xml(build_odm(name, study_oid, draft, values, created))
        if args.out:
            Path(args.out).write_text(text, encoding="utf-8", newline="\n")
            print(f"wrote {args.out}: {len(values)} values")
        else:
            sys.stdout.write(text)
        return 0
    if not args.out_dir:
        print("error: sdtm needs --out-dir", file=sys.stderr)
        return 2
    folder = Path(args.out_dir)
    folder.mkdir(parents=True, exist_ok=True)
    for domain, rows in build_sdtm(study_oid, draft, values).items():
        (folder / f"{domain.lower()}.csv").write_text(to_csv(rows), encoding="utf-8", newline="\n")
        print(f"wrote {folder / (domain.lower() + '.csv')}: {len(rows)} rows")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
