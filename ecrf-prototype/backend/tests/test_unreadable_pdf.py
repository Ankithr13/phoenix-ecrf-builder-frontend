"""A file that is not a valid PDF is refused, with or without poppler.

With poppler, pdffonts exits non-zero on a file it cannot open. That exit
code used to be ignored, the empty output read as "no fonts", and a corrupt
file was reported as a scan. Without poppler, the fallback opens the file
with pdfplumber, which raised an uncaught error and crashed the upload. The
GitHub runner has no poppler, which is how that one was found.
"""

import shutil
import subprocess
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


@pytest.mark.parametrize("content", BAD)
def test_a_corrupt_file_is_not_called_a_scan(tmp_path, poppler, content):
    path = tmp_path / "protocol.pdf"
    path.write_bytes(content)
    with pytest.raises(ingest.UnreadablePDFError, match="could not be read as a PDF"):
        ingest.load(str(path))


def test_a_real_scan_is_still_called_a_scan(tmp_path, poppler):
    pytest.importorskip("PIL")
    from PIL import Image
    path = tmp_path / "scan.pdf"
    Image.new("RGB", (200, 200), "white").save(path)   # a page that is only an image
    with pytest.raises(ingest.ScannedPDFError, match="no text layer") as e:
        ingest.load(str(path))
    assert not isinstance(e.value, ingest.UnreadablePDFError)


def test_the_sample_protocol_still_loads_with_poppler(poppler):
    assert ingest.load(str(SAMPLE)).pages > 0


def _fake_pdffonts(monkeypatch, behaviour):
    monkeypatch.setattr(ingest.shutil, "which", lambda name, *a, **k: "/usr/bin/pdffonts")
    seen = {}

    def run(cmd, **kwargs):
        seen.update(kwargs)
        return behaviour(cmd, kwargs)
    monkeypatch.setattr(ingest.subprocess, "run", run)
    return seen


def _hang(cmd, kwargs):
    raise subprocess.TimeoutExpired(cmd, kwargs.get("timeout"))


def _refuse(cmd, _kwargs):
    return subprocess.CompletedProcess(cmd, 1, stdout="", stderr="Syntax Error")


@pytest.mark.parametrize("behaviour", [_hang, _refuse], ids=["pdffonts-hangs", "pdffonts-refuses"])
def test_a_broken_file_poppler_cannot_read_is_unreadable_not_scanned(tmp_path, monkeypatch, behaviour):
    seen = _fake_pdffonts(monkeypatch, behaviour)
    path = tmp_path / "protocol.pdf"
    path.write_bytes(b"<html></html>")
    with pytest.raises(ingest.UnreadablePDFError, match="could not be read as a PDF"):
        ingest.load(str(path))
    assert seen["timeout"] == ingest.PDFFONTS_TIMEOUT_SECONDS


@pytest.mark.parametrize("behaviour", [_hang, _refuse], ids=["pdffonts-hangs", "pdffonts-refuses"])
def test_a_real_protocol_poppler_trips_on_is_still_read(monkeypatch, behaviour):
    # Poppler and pdfminer tolerate different defects; poppler failing must
    # not turn away a protocol pdfplumber can read.
    _fake_pdffonts(monkeypatch, behaviour)
    assert ingest.load(str(SAMPLE)).pages > 0
