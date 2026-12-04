"""The standards check: a form against Phoenix's Completion Guidelines and CRF library."""

from conftest import BUILDER
from test_lock_sites_data import site_client, sponsor_draft

from ecrf import standards
from ecrf.schema import DraftECRF, FieldDef, Source, VisitForm


def _field(name, type_="text", **kw) -> FieldDef:
    return FieldDef(name=name, type=type_, source=Source(section="1", quote="A quote long enough to be a quote."), **kw)


def test_guideline_rows_say_what_is_present_partial_or_missing():
    draft = DraftECRF(protocol_id=1, protocol_hash="h", version=1, backend="mock", model="recorded", forms=[
        VisitForm(visit="Foundation", form="Foundation", fields=[
            _field("Informed consent obtained", "boolean", cdash="DSDECOD"), _field("Consent date", "date", cdash="RFICDTC"),
            _field("Consent version"), _field("Year of birth", "integer"), _field("Sex", "choice", choices=["M", "F"], cdash="SEX"),
            _field("Race", "choice", choices=["WHITE"], cdash="RACE"), _field("Ethnicity", "choice", choices=["X"]),
            _field("Eligible", "boolean")]),
        VisitForm(visit="Day 1", form="Day 1", fields=[
            _field("Visit date", "date", cdash="SVSTDTC", allow_not_done=True), _field("Adverse Event Term", cdash="AETERM"),
            _field("AE Start Date", "date", cdash="AESTDTC")]),
        VisitForm(visit="Week 4", form="Week 4", fields=[_field("Weight", "decimal", unit="kg")]),
    ])
    rows = {r["form"]: r for r in standards.check(draft)["guidelines"]}
    assert rows["Subject Identification"]["status"] == "covered"
    assert rows["Informed Consent"]["status"] == "present" and rows["Demographics"]["status"] == "present"
    assert rows["Adverse Events"]["status"] == "partial"
    assert "Seriousness" in rows["Adverse Events"]["missing"] and "AE term" in rows["Adverse Events"]["found"]
    assert rows["Visit Forms"]["status"] == "partial" and rows["Visit Forms"]["visits_without"] == ["Week 4"]
    assert rows["Study Completion"]["status"] == "missing", "needed always, nothing on the form"
    assert rows["Medical History"]["status"] == "not_in_form", "only if the protocol calls for it"


def test_library_rows_report_matches_and_real_differences_only():
    draft = DraftECRF(protocol_id=1, protocol_hash="h", version=1, backend="mock", model="recorded", forms=[
        VisitForm(visit="Day 1", form="Day 1", fields=[
            _field("Systolic Blood Pressure", "integer", unit="mmHg", min=60, max=250, cdash="SYSBP"),
            _field("QTcF Interval", "integer", unit="ms", cdash="QTCF"),
            _field("ECG Result", "choice", cdash="EGINTPR",
                   choices=["Normal", "Abnormal clinically significant", "Abnormal not clinically significant"]),
            _field("Favourite colour", "text")]),
        VisitForm(visit="Week 4", form="Week 4", fields=[_field("Systolic Blood Pressure", "integer", unit="mmHg", cdash="SYSBP")]),
    ])
    report = standards.check(draft)
    rows = {r["field"]: r for r in report["library"]}
    assert rows["Systolic Blood Pressure"]["result"] == "differs"
    assert rows["Systolic Blood Pressure"]["differences"] == ["highest value is 250, library says 260"]
    assert rows["Systolic Blood Pressure"]["visits"] == ["Day 1", "Week 4"], "one row per field, every visit listed"
    assert rows["QTcF Interval"]["result"] == "matches", "ms and msec are one unit"
    assert rows["ECG Result"]["result"] == "matches", "punctuation in a choice is not a difference"
    assert rows["Favourite colour"]["result"] == "not_in_library"
    s = report["summary"]
    assert (s["fields"], s["in_library"], s["library_matches"], s["library_match_percent"]) == (4, 3, 2, 67)


def test_standards_route_is_read_only_and_scoped(client, demo_accounts):
    pid = sponsor_draft()
    builder = site_client(BUILDER)
    before = builder.get(f"/api/protocols/{pid}/draft").json()["version"]
    r = builder.get(f"/api/protocols/{pid}/standards")
    assert r.status_code == 200
    body = r.json()
    assert body["version"] == before and body["summary"]["fields"] > 0
    assert {g["form"] for g in body["guidelines"]} >= {"Informed Consent", "Adverse Events", "Study Completion"}
    assert builder.get(f"/api/protocols/{pid}/draft").json()["version"] == before, "checking never saves a version"
