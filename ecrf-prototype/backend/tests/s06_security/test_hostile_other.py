"""Hostile input against routes that need their own study: query text,
patient registration and protocol upload."""

import io
import tempfile

import pytest
from ecrf_testkit import dbtools
from ecrf_testkit.plugin import class_world

from .test_hostile_input import IDS, NASTY

pytestmark = [pytest.mark.api, pytest.mark.security]

seeded = class_world("seeded")
locked = class_world("locked")
empty = class_world("empty")


class TestQueryText:
    @pytest.mark.parametrize("text", NASTY[:12], ids=IDS[:12])
    def test_nasty_query_text_is_stored_and_returned_as_text(self, seeded, text):
        w = seeded
        n = NASTY.index(text)
        obs = w.row(f"BGH-{n % 10 + 1:03d}", "Week 4" if n >= 10 else "Screening", "HbA1c")
        r = w.raise_query(obs["id"], text)
        assert r.status_code in (200, 422), r.text
        if r.status_code == 200:
            mine = [q["text"] for q in w.queries() if q["observation_id"] == obs["id"]]
            assert mine in ([text], [text.strip()])

    @pytest.mark.parametrize("text", ["", "   ", "\n\t"])
    def test_an_empty_query_is_refused(self, seeded, text):
        obs = seeded.row("MRC-001", "Screening", "HbA1c")
        assert seeded.raise_query(obs["id"], text).status_code == 422


class TestRegistration:
    def test_registration_refuses_unknown_fields(self, locked):
        w = locked
        r = w.as_("site_coordinator").post(f"/api/studies/{w.pid}/subjects",
                                           json={"is_admin": True, "site_org_id": w.sites["MRC"]})
        assert r.status_code == 422
        assert w.subjects() == []

    @pytest.mark.parametrize("sex", ["female", "F", "<script>", 5, ["Female"]])
    def test_registration_refuses_a_sex_outside_the_list(self, locked, sex):
        r = locked.as_("site_coordinator").post(f"/api/studies/{locked.pid}/subjects", json={"sex": sex})
        assert r.status_code == 422
        assert locked.subjects() == []

    def test_an_empty_sex_means_not_recorded(self, locked):
        r = locked.as_("site_coordinator").post(f"/api/studies/{locked.pid}/subjects", json={"sex": ""})
        assert r.status_code == 200 and r.json()["sex"] is None


class TestUpload:
    def _upload(self, w, name, content=b"%PDF-1.4 not really", who="builder", kind="application/pdf"):
        return w.as_(who).post("/api/protocols/upload", files={"file": (name, io.BytesIO(content), kind)})

    @pytest.mark.parametrize("name", ["protocol.txt", "protocol.pdf.exe", "protocol", ".pdf", "protocol.PDF.html", "a.docx"])
    def test_only_pdf_names_are_accepted(self, empty, name):
        r = self._upload(empty, name)
        assert r.status_code == 400 and "Only PDF" in r.text

    @pytest.mark.parametrize("name", ["../../evil.pdf", "..\\..\\evil.pdf", "/etc/cron.d/evil.pdf", "C:\\Windows\\evil.pdf"])
    def test_a_path_in_the_file_name_cannot_leave_the_temporary_folder(self, empty, name, tmp_path, monkeypatch):
        # An upload is only ever written to a temporary folder, under a fixed
        # name, and deleted. The client's file name is never used as a path.
        folder = tmp_path / "a" / "tmp"
        folder.mkdir(parents=True)
        monkeypatch.setattr(tempfile, "tempdir", str(folder))
        r = self._upload(empty, name)
        assert r.status_code in (400, 422)
        assert dbtools.table_counts()["protocol"] == 0
        assert list(folder.iterdir()) == [], "the temporary copy is deleted"
        assert sorted(p.name for p in tmp_path.rglob("*")) == ["a", "tmp"], "nothing written beside it"

    @pytest.mark.parametrize("content", [b"", b"not a pdf at all", b"%PDF-1.4\n%%EOF", b"\x00" * 2048, b"<html></html>"])
    def test_a_file_that_is_not_a_real_pdf_is_refused_without_a_crash(self, empty, content):
        r = self._upload(empty, "protocol.pdf", content)
        assert r.status_code in (400, 422), r.text
        assert dbtools.table_counts()["protocol"] == 0

    def test_a_request_without_a_file_is_a_validation_error(self, empty):
        assert empty.as_("builder").post("/api/protocols/upload").status_code == 422

    @pytest.mark.parametrize("who", ["data_manager", "admin", "site_coordinator", "read_only"])
    def test_only_the_builder_uploads(self, empty, who):
        assert self._upload(empty, "protocol.pdf", who=who).status_code == 403
