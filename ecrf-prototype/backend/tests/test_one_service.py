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


def test_the_start_script_migrates_runs_the_worker_and_serves_the_pages():
    path = PROTOTYPE / "railway-start.sh"
    assert subprocess.run(["sh", "-n", str(path)]).returncode == 0, "valid shell"
    script = path.read_text()
    assert script.index("alembic upgrade head") < script.index("ecrf.worker") < script.index("uvicorn")
    assert "ECRF_FRONTEND_DIST" in script and 'ECRF_WORKER:-on' in script


def test_requirements_cover_the_backend():
    import tomllib
    wanted = {d.split(">")[0].split("[")[0] for d in
              tomllib.loads((PROTOTYPE / "backend" / "pyproject.toml").read_text())["project"]["dependencies"]}
    listed = {line.split(">")[0].split("[")[0] for line in (PROTOTYPE / "requirements.txt").read_text().splitlines()
              if line and not line.startswith("#")}
    assert wanted <= listed, wanted - listed
