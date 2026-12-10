"""Railway's one service: the API, the built frontend and the extraction worker."""

import json
import subprocess
from pathlib import Path

PROTOTYPE = Path(__file__).resolve().parents[2]


def test_the_built_frontend_is_served_beside_the_api(tmp_path):
    """Pages from the build, /api untouched, deep links are pages."""
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from ecrf.api import frontend

    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<div id=root></div>")
    (tmp_path / "assets" / "app.js").write_text("console.log(1)")
    (tmp_path / "logo.png").write_bytes(b"png")
    app = FastAPI()

    @app.get("/api/health")
    def health():
        return {"ok": True}

    frontend.mount(app, tmp_path)
    c = TestClient(app)
    assert c.get("/api/health").json() == {"ok": True}
    assert c.get("/api/nothing-here").status_code == 404
    assert c.get("/").text == "<div id=root></div>"
    assert c.get("/site/s/1/patients/BGH-001").text == "<div id=root></div>", "a deep link is a page"
    assert c.get("/assets/app.js").text == "console.log(1)"
    assert c.get("/logo.png").content == b"png"
    assert c.get("/../../etc/passwd").text == "<div id=root></div>", "no path escapes the build folder"


def test_railpack_builds_the_frontend_and_starts_through_the_script():
    cfg = json.loads((PROTOTYPE / "railpack.json").read_text())
    assert cfg["packages"]["node"] and cfg["deploy"]["startCommand"] == "sh railway-start.sh"
    assert any("npm run build" in c for c in cfg["steps"]["build"]["commands"])


def test_the_image_has_poppler_like_the_dockerfile():
    """pdffonts (poppler-utils) is how an upload is checked for a scan on every
    page. Without it the check falls back to the first three pages and turns
    away a protocol whose text starts on page four. "..." keeps the packages
    Railpack adds itself."""
    cfg = json.loads((PROTOTYPE / "railpack.json").read_text())
    assert cfg["deploy"]["aptPackages"] == ["...", "poppler-utils"]
    assert "poppler-utils" in (PROTOTYPE / "backend" / "Dockerfile").read_text()


def test_the_start_script_migrates_runs_the_worker_and_serves_the_pages():
    path = PROTOTYPE / "railway-start.sh"
    assert subprocess.run(["sh", "-n", str(path)]).returncode == 0, "valid shell"
    script = path.read_text()
    assert script.index("alembic upgrade head") < script.index("ecrf.worker") < script.index("uvicorn")
    assert "ECRF_FRONTEND_DIST" in script and 'ECRF_WORKER:-on' in script


def _extract_mode(tmp_path, **env):
    """EXTRACT_MODE as the start script leaves it, with python and uvicorn
    replaced by stubs so nothing real starts."""
    import os
    stubs = tmp_path / "bin"
    stubs.mkdir(exist_ok=True)
    # The worker stub ends its restart loop, so no background process is left.
    (stubs / "python").write_text('#!/bin/sh\n'
                                  'if [ "$2" = "uvicorn" ]; then echo "EXTRACT_MODE=${EXTRACT_MODE:-}"; fi\n'
                                  'if [ "$2" = "ecrf.worker" ]; then kill -9 "$PPID"; fi\n')
    (stubs / "python").chmod(0o755)
    clean = {k: v for k, v in os.environ.items() if k not in ("EXTRACT_MODE", "ECRF_WORKER")}
    clean["PATH"] = f"{stubs}{os.pathsep}{clean['PATH']}"
    r = subprocess.run(["sh", str(PROTOTYPE / "railway-start.sh")], env={**clean, **env},
                       capture_output=True, text=True, timeout=30)
    return next(line.split("=", 1)[1] for line in r.stdout.splitlines() if line.startswith("EXTRACT_MODE="))


def test_extractions_are_queued_by_default_with_the_worker_built_in(tmp_path):
    assert _extract_mode(tmp_path) == "queue"


def test_extractions_are_queued_by_default_with_a_separate_worker(tmp_path):
    """ECRF_WORKER=off means a separate worker service takes the jobs, so the
    API must still queue them rather than run them inside the request."""
    assert _extract_mode(tmp_path, ECRF_WORKER="off") == "queue"


def test_an_extract_mode_set_on_the_service_wins(tmp_path):
    assert _extract_mode(tmp_path, ECRF_WORKER="off", EXTRACT_MODE="inline") == "inline"
    assert _extract_mode(tmp_path, EXTRACT_MODE="inline") == "inline"


def test_requirements_cover_the_backend():
    import tomllib
    wanted = {d.split(">")[0].split("[")[0] for d in
              tomllib.loads((PROTOTYPE / "backend" / "pyproject.toml").read_text())["project"]["dependencies"]}
    listed = {line.split(">")[0].split("[")[0] for line in (PROTOTYPE / "requirements.txt").read_text().splitlines()
              if line and not line.startswith("#")}
    assert wanted <= listed, wanted - listed


def test_index_html_is_never_cached_but_assets_may_be(tmp_path):
    """After a deploy the browser must fetch the index.html that names the new
    bundles; a cached one would load bundles that no longer exist."""
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from ecrf.api import frontend

    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<div id=root></div>")
    (tmp_path / "assets" / "app.js").write_text("console.log(1)")
    app = FastAPI()
    frontend.mount(app, tmp_path)
    c = TestClient(app)
    for path in ("/", "/index.html", "/site/s/1/patients/BGH-001"):
        assert c.get(path).headers["cache-control"] == "no-cache", path
    assert "no-cache" not in c.get("/assets/app.js").headers.get("cache-control", "")
