"""A file that is not a valid PDF is refused, with or without poppler.

With poppler, pdffonts finds no fonts and the file is refused as having no
text layer. Without it, the fallback opens the file with pdfplumber, which
raised an uncaught error and crashed the upload. The GitHub runner has no
poppler, which is how this was found.
"""

import shutil
from pathlib import Path

import pytest

from ecrf import ingest

SAMPLE = Path(__file__).parent.parent / "data" / "sample" / "PHX-401-201_protocol.pdf"
BAD = [b"", b"not a pdf at all", b"%PDF-1.4\n%%EOF", b"\x00" * 2048, b"<html></html>"]


@pytest.fixture(params=[True, False], ids=["with-poppler", "without-poppler"])
def poppler(request, monkeypatch):
    if not request.param:
        real = shutil.which
        monkeypatch.setattr(ingest.shutil, "which", lambda name, *a, **k: None if name == "pdffonts" else real(name, *a, **k))
    elif not shutil.which("pdffonts"):
        pytest.skip("poppler is not installed here")
    return request.param


@pytest.mark.parametrize("content", BAD)
def test_a_bad_file_is_refused_not_crashed(tmp_path, poppler, content):
    path = tmp_path / "protocol.pdf"
    path.write_bytes(content)
    with pytest.raises(ingest.ScannedPDFError):
        ingest.load(str(path))


def test_the_fallback_names_the_real_problem(tmp_path, monkeypatch):
    monkeypatch.setattr(ingest.shutil, "which", lambda name, *a, **k: None)
    path = tmp_path / "protocol.pdf"
    path.write_bytes(b"<html></html>")
    with pytest.raises(ingest.UnreadablePDFError, match="could not be read as a PDF"):
        ingest.load(str(path))


def test_the_sample_protocol_still_loads_without_poppler(monkeypatch):
    monkeypatch.setattr(ingest.shutil, "which", lambda name, *a, **k: None)
    assert ingest.load(str(SAMPLE)).pages > 0
