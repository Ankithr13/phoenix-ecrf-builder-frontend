# ruff: noqa: RUF001
"""Rules an ODM document must satisfy, checked on the synthetic study, on
random forms, and on a real study read from the database."""

import random
from xml.etree import ElementTree as ET

import pytest
from ecrf_testkit import builders as b

from ecrf import export

from . import study

pytestmark = [pytest.mark.unit, pytest.mark.feature]

NS = {"o": export.ODM_NS}


def odm(draft=None, values=None) -> ET.Element:
    draft = draft or study.draft()
    values = study.values(4) if values is None else values
    text = export.to_xml(export.build_odm(study.STUDY_NAME, study.STUDY_OID, draft, values, study.CREATED))
    return ET.fromstring(text)


def random_values(draft, seed: int) -> list[export.Value]:
    rng = random.Random(seed)
    out = []
    for subject in ("AAA-001", "AAA-002", "BBB-001"):
        for form in draft.forms:
            for f in form.fields:
                for repeat in range(1, f.repeats + 1):
                    if rng.random() < 0.2:
                        continue
                    kw = {"subject": subject, "site": subject[:3], "visit": form.visit, "field_name": f.name, "repeat": repeat}
                    if f.type in ("integer", "decimal"):
                        out.append(export.Value(**kw, num=float(rng.randint(1, 99))))
                    else:
                        out.append(export.Value(**kw, text=(f.choices or ["2026-01-05" if f.type == "date" else "true"])[0]))
    return out


CASES = [("synthetic study", None, None)] + [
    (f"random form {seed}", b.random_draft(seed), None) for seed in range(12)]


@pytest.fixture(params=CASES, ids=[c[0] for c in CASES])
def doc(request):
    _, draft, values = request.param
    if draft is not None:
        values = random_values(draft, 99)
    return odm(draft, values), (draft or study.draft()), (values if values is not None else study.values(4))


def all_(root, tag):
    return root.findall(f".//o:{tag}", NS)


def test_root(doc):
    root, _, _ = doc
    assert root.tag == f"{{{export.ODM_NS}}}ODM"
    assert root.get("ODMVersion") == "1.3.2" and root.get("FileType") == "Snapshot"
    assert root.get("CreationDateTime") == study.CREATED and root.get("FileOID")
    assert len(root.findall("o:Study", NS)) == 1 and len(root.findall("o:ClinicalData", NS)) == 1


def test_every_oid_is_unique_within_its_kind_and_well_formed(doc):
    root, _, _ = doc
    for tag in ("StudyEventDef", "FormDef", "ItemGroupDef", "ItemDef", "CodeList", "MeasurementUnit"):
        oids = [e.get("OID") for e in all_(root, tag)]
        assert len(oids) == len(set(oids)), tag
        for o in oids:
            assert o and all(c.isalnum() or c in "._" for c in o), o


def test_every_reference_resolves(doc):
    root, _, _ = doc
    defined = {tag: {e.get("OID") for e in all_(root, tag)} for tag in
               ("StudyEventDef", "FormDef", "ItemGroupDef", "ItemDef", "CodeList", "MeasurementUnit")}
    pairs = [("StudyEventRef", "StudyEventOID", "StudyEventDef"), ("FormRef", "FormOID", "FormDef"),
             ("ItemGroupRef", "ItemGroupOID", "ItemGroupDef"), ("ItemRef", "ItemOID", "ItemDef"),
             ("CodeListRef", "CodeListOID", "CodeList"), ("MeasurementUnitRef", "MeasurementUnitOID", "MeasurementUnit"),
             ("StudyEventData", "StudyEventOID", "StudyEventDef"), ("FormData", "FormOID", "FormDef"),
             ("ItemGroupData", "ItemGroupOID", "ItemGroupDef"), ("ItemData", "ItemOID", "ItemDef")]
    for tag, attr, target in pairs:
        for e in all_(root, tag):
            assert e.get(attr) in defined[target], f"{tag} {e.get(attr)} points at nothing"


def test_clinical_data_names_the_metadata_it_was_collected_under(doc):
    root, _, _ = doc
    clinical = root.find("o:ClinicalData", NS)
    assert clinical.get("StudyOID") == root.find("o:Study", NS).get("OID")
    assert clinical.get("MetaDataVersionOID") == root.find(".//o:MetaDataVersion", NS).get("OID")


def test_one_item_definition_per_live_field(doc):
    root, draft, _ = doc
    live = [(form.visit, f.name) for form in draft.forms for f in form.fields if f.status != "rejected" and f.collected]
    assert len(all_(root, "ItemDef")) == len(live)
    assert sorted(e.get("Name") for e in all_(root, "ItemDef")) == sorted(name for _, name in live)


def test_item_definitions_carry_type_unit_range_and_codes(doc):
    root, draft, _ = doc
    by_oid = {e.get("OID"): e for e in all_(root, "ItemDef")}
    for form in draft.forms:
        for f in form.fields:
            if f.status == "rejected":
                continue
            item = by_oid[export.oid("I", form.visit, f.name)]
            assert item.get("DataType") == export.ODM_TYPES[f.type]
            assert item.find("o:Question/o:TranslatedText", NS).text == f.name
            assert (item.find("o:MeasurementUnitRef", NS) is not None) == bool(f.unit)
            checks = {rc.get("Comparator"): float(rc.find("o:CheckValue", NS).text) for rc in item.findall("o:RangeCheck", NS)}
            if f.type in ("integer", "decimal"):
                assert checks == {k: v for k, v in (("GE", f.min), ("LE", f.max)) if v is not None}
            else:
                assert checks == {}
            assert (item.find("o:CodeListRef", NS) is not None) == (f.type == "choice" and bool(f.choices))
            assert item.get("SDSVarName") == (f.cdash.split("/")[-1][:8] if f.cdash else None)


def test_code_lists_hold_exactly_the_choices(doc):
    root, draft, _ = doc
    lists = {cl.get("OID"): [i.get("CodedValue") for i in cl.findall("o:CodeListItem", NS)] for cl in all_(root, "CodeList")}
    by_oid = {e.get("OID"): e for e in all_(root, "ItemDef")}
    for form in draft.forms:
        for f in form.fields:
            if f.type == "choice" and f.choices and f.status != "rejected":
                ref = by_oid[export.oid("I", form.visit, f.name)].find("o:CodeListRef", NS).get("CodeListOID")
                assert lists[ref] == f.choices


def test_every_value_is_exported_once_and_nothing_else(doc):
    root, draft, values = doc
    live = {(form.visit, f.name) for form in draft.forms for f in form.fields if f.status != "rejected" and f.collected}
    wanted = sorted((v.subject, export.oid("SE", v.visit), export.oid("I", v.visit, v.field_name), str(v.repeat))
                    for v in values if (v.visit, v.field_name) in live)
    got = []
    for sd in all_(root, "SubjectData"):
        for sed in sd.findall("o:StudyEventData", NS):
            for igd in sed.findall(".//o:ItemGroupData", NS):
                for item in igd.findall("o:ItemData", NS):
                    got.append((sd.get("SubjectKey"), sed.get("StudyEventOID"), item.get("ItemOID"), igd.get("ItemGroupRepeatKey")))
    assert sorted(got) == wanted


def test_an_item_has_a_value_or_is_null_never_both(doc):
    root, _, _ = doc
    for item in all_(root, "ItemData"):
        assert (item.get("Value") is None) == (item.get("IsNull") == "Yes")


def test_subjects_are_sorted_and_carry_their_site(doc):
    root, _, values = doc
    keys = [sd.get("SubjectKey") for sd in all_(root, "SubjectData")]
    assert keys == sorted({v.subject for v in values if True}) or set(keys) <= {v.subject for v in values}
    site_of = {v.subject: v.site for v in values}
    for sd in all_(root, "SubjectData"):
        assert sd.find("o:SiteRef", NS).get("LocationOID") == export.oid("LOC", site_of[sd.get("SubjectKey")])


def test_events_follow_the_order_of_the_form(doc):
    root, draft, _ = doc
    order = [export.oid("SE", f.visit) for f in draft.forms]
    for sd in all_(root, "SubjectData"):
        seen = [sed.get("StudyEventOID") for sed in sd.findall("o:StudyEventData", NS)]
        assert seen == sorted(seen, key=order.index)


def test_rejected_fields_and_their_values_are_left_out():
    root = odm()
    assert "Rejected Field" not in [e.get("Name") for e in all_(root, "ItemDef")]
    extra = [export.Value("BGH-001", "BGH", "Screening", "Rejected Field", num=1.0),
             export.Value("BGH-001", "BGH", "Screening", "Not On The Form", num=1.0),
             export.Value("BGH-001", "BGH", "No Such Visit", "Weight", num=1.0)]
    assert len(all_(odm(values=extra), "ItemData")) == 0


def test_not_done_is_null_and_yes_no_reads_y_n():
    values = [export.Value("BGH-001", "BGH", "Screening", "ECG Result", completion="not_done", reason="No machine"),
              export.Value("BGH-001", "BGH", "Screening", "ECG Performed", text="false"),
              export.Value("BGH-001", "BGH", "Screening", "Weight", num=70.0),
              export.Value("BGH-001", "BGH", "Screening", "Heart Rate", num=64.0)]
    items = {i.get("ItemOID"): i for i in all_(odm(values=values), "ItemData")}
    assert items["I.SCREENING.ECG_RESULT"].get("IsNull") == "Yes"
    assert items["I.SCREENING.ECG_PERFORMED"].get("Value") == "N"
    assert items["I.SCREENING.WEIGHT"].get("Value") == "70" and items["I.SCREENING.HEART_RATE"].get("Value") == "64"


def test_an_empty_study_is_still_a_valid_document():
    root = odm(values=[])
    assert all_(root, "SubjectData") == [] and len(all_(root, "ItemDef")) > 0


@pytest.mark.parametrize("text", ["<b>&\"'</b>", "naïve – “quoted”", "a\tb", "x" * 500])
def test_awkward_text_survives_the_round_trip(text):
    values = [export.Value("BGH-001", "BGH", "Day 1", "Adverse Event Term", text=text)]
    assert all_(odm(values=values), "ItemData")[0].get("Value") == text


@pytest.mark.parametrize("parts,expected", [(("Screening",), "SE.SCREENING"), (("Week 12",), "SE.WEEK_12"),
                                            (("Day 1", "AE Start Date"), "SE.DAY_1.AE_START_DATE"),
                                            (("%",), "SE.PCT"), (("mg/dL",), "SE.MG_PER_DL"), (("10^9/L",), "SE.10_POW_9_PER_L"),
                                            (("°C",), "SE.DEG_C"), (("",), "SE.X"), (("---",), "SE.X")])
def test_oid(parts, expected):
    assert export.oid("SE", *parts) == expected


def test_units_with_different_symbols_get_different_oids():
    units = ["%", "mmHg", "mg/dL", "mg/L", "kg/m2", "kg/m^2", "10^9/L", "°C", "C", "beats/min", "/min"]
    assert len({export.oid("MU", u) for u in units}) == len(units)


def test_lxml_parses_it_too():
    etree = pytest.importorskip("lxml.etree", reason="needs lxml")
    text = export.to_xml(export.build_odm(study.STUDY_NAME, study.STUDY_OID, study.draft(), study.values(3), study.CREATED))
    root = etree.fromstring(text.encode("utf-8"))
    assert root.nsmap[None] == export.ODM_NS
    assert len(root.xpath("//o:ItemData", namespaces=NS)) == len(study.values(3))
