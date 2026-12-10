"""railway-start.sh: what happens when Railway stops a deploy."""

import subprocess
from pathlib import Path

PROTOTYPE = Path(__file__).resolve().parents[2]


def test_sigterm_stops_the_worker_and_the_web_server_cleanly(tmp_path):
    """Railway stops a deploy with SIGTERM. The worker must be told (so it
    finishes its job instead of being killed), must not be restarted after
    stopping cleanly, and the script must exit."""
    import os
    import signal
    import time
    stubs, marks = tmp_path / "bin", tmp_path / "marks"
    stubs.mkdir()
    marks.mkdir()
    (stubs / "python").write_text(
        '#!/bin/sh\n'
        f'M="{marks}"\n'
        'case "$2" in\n'
        '  alembic) exit 0 ;;\n'
        '  ecrf.worker) echo started >> "$M/worker"; trap \'echo term >> "$M/worker"; exit 0\' TERM;'
        ' while true; do sleep 0.1; done ;;\n'
        '  uvicorn) trap \'echo term >> "$M/web"; exit 0\' TERM; while true; do sleep 0.1; done ;;\n'
        'esac\n')
    (stubs / "python").chmod(0o755)
    env = {k: v for k, v in os.environ.items() if k not in ("EXTRACT_MODE", "ECRF_WORKER")}
    env["PATH"] = f"{stubs}{os.pathsep}{env['PATH']}"
    proc = subprocess.Popen(["sh", str(PROTOTYPE / "railway-start.sh")], env=env)
    deadline = time.time() + 10
    while not ((marks / "worker").exists() and time.time() < deadline):
        time.sleep(0.1)
    time.sleep(0.5)  # let uvicorn's stub set its trap
    proc.send_signal(signal.SIGTERM)
    assert proc.wait(timeout=10) == 0
    worker = (marks / "worker").read_text().split()
    assert worker == ["started", "term"]  # told to stop, and not started again
    assert (marks / "web").read_text().split() == ["term"]
