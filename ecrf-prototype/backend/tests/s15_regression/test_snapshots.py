"""A freshly built study is, file for file, the study in cases/."""

import csv
import io

import pytest
from ecrf_testkit import branch, cases, forms

from . import snapshot

pytestmark = [pytest.mark.api, pytest.mark.golden, pytest.mark.slow]

FOLDER = cases.folder(__file__)
FILES = sorted(str(p.relative_to(FOLDER)).replace("\\", "/") for p in FOLDER.rglob("*") if p.is_file())
HINT = "if the change is intended run python tests/s15_regression/make_cases.py and review the difference"


@pytest.fixture(scope="module")
def built(approved_world):
    return snapshot.everything(approved_world)


def test_the_same_files_are_produced(built):
    assert sorted(built) == FILES


@pytest.mark.parametrize("name", FILES)
def test_snapshot(built, name):
    assert built[name] == cases.read_text(__file__, name), f"cases/{name} differs; {HINT}"


def test_building_again_gives_the_same_text(approved_world, built):
    again = snapshot.everything(approved_world)
    assert again == built


class TestWhatTheSnapshotsSay:
    """Facts about the sample study, read from the files, so a reviewer can
    see at a glance what a snapshot change would mean."""

    def rows(self, name):
        return list(csv.DictReader(io.StringIO(cases.read_text(__file__, name))))

    def test_twenty_patients_ten_per_site_all_approved(self):
        rows = self.rows("values.csv")
        assert len(rows) == 731 and {r["status"] for r in rows} == {"approved"}
        by_site = {s: {r["subject"] for r in rows if r["site"] == s} for s in ("BGH", "MRC")}
        assert len(by_site["BGH"]) == len(by_site["MRC"]) == 10

    @branch.gap("library limits are converted into the field's unit: on a branch without that, fasting glucose "
                "in mmol/L carries the library's mg/dL limits and the seeded values fall outside them")
    def test_every_value_is_inside_its_range(self):
        ranges = {(f["visit"], f["name"]): (f["min"], f["max"]) for f in cases.load(__file__, "form.jsonl")}
        for r in self.rows("values.csv"):
            lo, hi = ranges[(r["visit"], r["field"])]
            if lo is not None and r["value"]:
                assert float(r["value"]) >= lo, r
            if hi is not None and r["value"]:
                assert float(r["value"]) <= hi, r

    def test_blood_pressure_is_always_in_triplicate_and_diastolic_below_systolic(self):
        by = {}
        for r in self.rows("values.csv"):
            if r["field"] in (forms.SBP, forms.DBP):
                by.setdefault((r["subject"], r["visit"]), {}).setdefault(r["field"], {})[int(r["repeat"])] = float(r["value"])
        assert by
        for readings in by.values():
            assert set(readings[forms.SBP]) == set(readings[forms.DBP]) == {1, 2, 3}
            assert all(readings[forms.DBP][n] < readings[forms.SBP][n] for n in (1, 2, 3))

    def test_the_form_has_the_sample_visits_and_one_visit_date_each(self):
        fields = cases.load(__file__, "form.jsonl")
        assert list(dict.fromkeys(f["visit"] for f in fields)) == list(forms.SAMPLE_VISITS)
        for visit in forms.SAMPLE_MODEL_VISITS:
            assert sum(f["visit"] == visit and f["name"] == forms.VISIT_DATE for f in fields) == 1
        assert {f["status"] for f in fields} == {"approved"}

    def test_only_format_checks_are_hard(self):
        checks = cases.load(__file__, "edit_checks.jsonl")
        assert {c["type"] for c in checks if c["severity"] == "hard"} == {"format"}
        assert len(checks) == 126

    def test_listings_have_a_header_and_one_row_per_patient_visit_repeat(self):
        for name in FILES:
            if name.startswith("listings/"):
                rows = self.rows(name)
                assert rows and {"Subject", "Site", "Visit", "Repeat", "Status"} <= set(rows[0])
                assert {r["Status"] for r in rows} == {"approved"}

    def test_every_casebook_names_its_patient_and_says_the_data_is_synthetic(self):
        books = [n for n in FILES if n.startswith("casebooks/")]
        assert len(books) == 20
        for name in books:
            text = cases.read_text(__file__, name)
            subject = name.split("/")[1].removesuffix(".txt")
            assert f"Casebook: {subject}" in text and "Synthetic data only" in text
            assert "<date>" in text and "not signed" in text

    def test_the_blank_crf_lists_every_field(self):
        text = cases.read_text(__file__, "blank_crf.txt")
        for f in cases.load(__file__, "form.jsonl"):
            assert f["name"] in text, f["name"]

    def test_no_snapshot_holds_a_timestamp_or_a_secret(self):
        import re
        for name in FILES:
            text = cases.read_text(__file__, name)
            assert not re.search(r"\d{2}:\d{2}:\d{2}", text), name
            assert "password" not in text.lower() and "scrypt" not in text and "secret" not in text.lower(), name

    def test_roles_snapshot_matches_the_permission_code(self):
        from ecrf.auth import permissions
        roles = cases.read_json(__file__, "roles.json")
        for spec in roles.values():
            assert spec["permissions"] == sorted(permissions.PERMISSIONS[spec["role"]])
