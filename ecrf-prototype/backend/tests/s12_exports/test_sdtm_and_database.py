"""SDTM-style datasets, and both exports for a study read from the database."""

import csv
import io
from xml.etree import ElementTree as ET

import pytest
from ecrf_testkit import dbtools

from ecrf import export
from ecrf.storage import db

from . import study

pytestmark = [pytest.mark.feature]

NS = {"o": export.ODM_NS}


@pytest.fixture(scope="module")
def tables():
    return export.build_sdtm(study.STUDY_OID, study.draft(), study.values(5))


def test_one_dataset_per_domain_in_alphabetical_order(tables):
    assert list(tables) == ["AE", "EG", "LB", "VS"]
    for domain, rows in tables.items():
        assert {r["DOMAIN"] for r in rows} == {domain}


def test_fields_without_a_domain_are_in_no_dataset(tables):
    tests = {r["TEST"] for rows in tables.values() for r in rows}
    assert "ECG Performed" not in tests and "Visit date" not in tests and "Rejected Field" not in tests


def test_sequence_numbers_run_from_one_per_subject_and_domain(tables):
    for rows in tables.values():
        by_subject: dict[str, list[int]] = {}
        for r in rows:
            by_subject.setdefault(r["USUBJID"], []).append(r["SEQ"])
        for seqs in by_subject.values():
            assert seqs == list(range(1, len(seqs) + 1))


def test_rows_are_ordered_by_subject_then_visit(tables):
    for rows in tables.values():
        keys = [(r["USUBJID"], r["VISITNUM"]) for r in rows]
        assert keys == sorted(keys)


def test_every_exportable_value_is_one_row(tables):
    draft = study.draft()
    in_domain = {(f.visit, x.name) for f in draft.forms for x in f.fields if x.domain and x.status != "rejected"}
    wanted = sum((v.visit, v.field_name) in in_domain for v in study.values(5))
    assert sum(len(rows) for rows in tables.values()) == wanted


def test_identifiers_and_codes(tables):
    for rows in tables.values():
        for r in rows:
            assert r["STUDYID"] == study.STUDY_OID and r["USUBJID"].startswith(f"{study.STUDY_OID}-")
            assert r["TESTCD"] == r["TESTCD"].upper() and 1 <= len(r["TESTCD"]) <= 8 and r["TESTCD"].isalnum()
            assert r["VISIT"] in study.VISITS and r["VISITNUM"] == study.VISITS.index(r["VISIT"]) + 1


def test_results_units_and_not_done(tables):
    for rows in tables.values():
        for r in rows:
            if r["STAT"] == "NOT DONE":
                assert r["ORRES"] == "" and r["ORRESU"] == "" and r["STRESN"] == "" and r["REASND"]
            else:
                assert r["ORRES"] != "" and r["REASND"] == ""
                if r["STRESN"]:
                    assert float(r["STRESN"]) == float(r["ORRES"])
    assert any(r["STAT"] == "NOT DONE" for r in tables["EG"])
    assert {r["ORRESU"] for r in tables["VS"] if r["TESTCD"] == "SYSBP"} == {"mmHg"}


def test_csv_has_the_standard_columns_and_reads_back(tables):
    text = export.to_csv(tables["VS"])
    rows = list(csv.DictReader(io.StringIO(text)))
    assert list(rows[0]) == export.SDTM_COLUMNS and len(rows) == len(tables["VS"])
    assert rows[0]["TESTCD"] == tables["VS"][0]["TESTCD"] and "\r" not in text


def test_csv_cells_cannot_run_as_formulas(tables):
    """The CLI's SDTM tables use the same escaping as the listing export: a
    value a site typed is never run by a spreadsheet, and numbers stay numbers."""
    row = {**tables["VS"][0], "ORRES": "=HYPERLINK(\"http://x\")", "REASND": "@SUM(A1)", "STRESN": "-5"}
    out = next(csv.DictReader(io.StringIO(export.to_csv([row]))))
    assert out["ORRES"] == "'=HYPERLINK(\"http://x\")" and out["REASND"] == "'@SUM(A1)"
    assert out["STRESN"] == "-5" and out["SEQ"] == str(row["SEQ"])


def test_no_values_means_no_datasets():
    assert export.build_sdtm(study.STUDY_OID, study.draft(), []) == {}


@pytest.mark.parametrize("value,kind,expected", [(70.0, "decimal", "70"), (70.5, "decimal", "70.5"), (120.0, "integer", "120"),
                                                 (0.0, "integer", "0"), (1e-3, "decimal", "0.001")])
def test_numbers_are_written_plainly(value, kind, expected):
    from ecrf_testkit import builders as b
    assert export.shown(export.Value("S", "X", "V", "F", num=value), b.field("F", kind)) == expected


# ----------------------------------------------------------- the database

@pytest.mark.api
class TestFromTheDatabase:
    def test_an_approved_study_has_nothing_left_submitted(self, approved_world):
        with db.session() as s:
            _, _, submitted = export.load(s, approved_world.pid, ("submitted",))
        assert submitted == []

    def test_load_returns_the_locked_form_and_every_approved_value(self, approved_world):
        with db.session() as s:
            name, draft, values = export.load(s, approved_world.pid)
        assert name.startswith("PHX-401-201") and len(values) == 731
        assert {v.site for v in values} == {"BGH", "MRC"} and {v.status for v in values} == {"approved"}
        assert [f.visit for f in draft.forms] == [f["visit"] for f in approved_world.draft()["forms"]]

    def test_odm_of_the_real_study_resolves_and_counts(self, approved_world):
        with db.session() as s:
            name, draft, values = export.load(s, approved_world.pid)
        root = ET.fromstring(export.to_xml(export.build_odm(name, "S.1", draft, values, "2026-01-01T00:00:00")))
        assert len(root.findall(".//o:ItemData", NS)) == 731
        assert len(root.findall(".//o:SubjectData", NS)) == 20
        defined = {e.get("OID") for e in root.findall(".//o:ItemDef", NS)}
        assert {e.get("ItemOID") for e in root.findall(".//o:ItemData", NS)} <= defined

    def test_sdtm_of_the_real_study(self, approved_world):
        with db.session() as s:
            _, draft, values = export.load(s, approved_world.pid)
        tables = export.build_sdtm("S.1", draft, values)
        assert "VS" in tables and all(r["USUBJID"].startswith("S.1-") for r in tables["VS"])
        assert {r["TESTCD"] for r in tables["VS"]} >= {"SYSBP", "DIABP", "WEIGHT"}

    def test_exporting_writes_nothing(self, approved_world):
        before = dbtools.table_counts()
        with db.session() as s:
            export.load(s, approved_world.pid)
        assert dbtools.table_counts() == before

    def test_unknown_study(self, approved_world):
        with db.session() as s, pytest.raises(LookupError, match="no study"):
            export.load(s, 999999)

    def test_command_line_odm(self, approved_world, tmp_path, capsys):
        out = tmp_path / "study.xml"
        assert export.main(["odm", "--protocol", str(approved_world.pid), "--out", str(out), "--created", "2026-01-01T00:00:00"]) == 0
        assert "731 values" in capsys.readouterr().out
        root = ET.parse(out).getroot()
        assert root.get("CreationDateTime") == "2026-01-01T00:00:00" and len(root.findall(".//o:ItemData", NS)) == 731
        again = tmp_path / "again.xml"
        export.main(["odm", "--protocol", str(approved_world.pid), "--out", str(again), "--created", "2026-01-01T00:00:00"])
        assert out.read_bytes() == again.read_bytes(), "the same study and timestamp give the same file"

    def test_command_line_odm_to_standard_output(self, approved_world, capsys):
        assert export.main(["odm", "--protocol", str(approved_world.pid), "--status", "draft"]) == 0
        text = capsys.readouterr().out
        assert text.startswith("<?xml") and "<ItemData" not in text

    def test_command_line_sdtm(self, approved_world, tmp_path, capsys):
        assert export.main(["sdtm", "--protocol", str(approved_world.pid), "--out-dir", str(tmp_path / "sdtm")]) == 0
        files = sorted(p.name for p in (tmp_path / "sdtm").iterdir())
        assert "vs.csv" in files and all(n == n.lower() and n.endswith(".csv") for n in files)
        assert "wrote" in capsys.readouterr().out

    def test_command_line_refusals(self, approved_world, capsys):
        assert export.main(["sdtm", "--protocol", str(approved_world.pid)]) == 2
        assert export.main(["odm", "--protocol", "999999"]) == 1
        assert "error" in capsys.readouterr().err
