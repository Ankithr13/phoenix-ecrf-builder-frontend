"""scripts/load_postgres.py: the guard that stops it running on the wrong URL.
Loading itself is checked by hand against PostgreSQL (it builds the demo story
and compares the independent results on both databases)."""

import os
import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "load_postgres.py"


def test_a_railway_reference_is_refused_before_anything_connects():
    env = {**os.environ, "DATABASE_URL": "${{Postgres.DATABASE_URL}}"}
    r = subprocess.run([sys.executable, str(SCRIPT), "--migrate-only"], env=env, capture_output=True, text=True)
    assert r.returncode != 0
    assert "Railway reference" in r.stderr + r.stdout
