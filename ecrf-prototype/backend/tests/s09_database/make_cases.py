"""Writes cases/schema.json: the database schema after every migration has run.

    python tests/s09_database/make_cases.py

A snapshot, so that a migration which changes a table shows up in review as
a change to this file as well.
"""

import json
import os
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).parent
BACKEND = HERE.parents[1]
CASES = HERE / "cases"


def schema() -> dict:
    if "ecrf" not in sys.modules:
        tmp = tempfile.mkdtemp(prefix="ecrf-schema-")
        os.environ.setdefault("DATABASE_URL", f"sqlite:///{tmp}/schema.db")
        os.environ.setdefault("ECRF_UPLOAD_DIR", f"{tmp}/uploads")
    for p in (str(BACKEND), str(BACKEND / "tests")):
        if p not in sys.path:
            sys.path.insert(0, p)
    from s09_database import scratch
    with scratch.database() as (cfg, engine):
        scratch.upgrade(cfg)
        return {"revision": scratch.current(engine), "tables": scratch.describe(engine)}


TABLES = {"schema.json": schema}


def dumps(value) -> str:
    return json.dumps(value, indent=1, sort_keys=True) + "\n"


def main() -> None:
    CASES.mkdir(exist_ok=True)
    for name, make in TABLES.items():
        text = dumps(make())
        (CASES / name).write_text(text, encoding="utf-8", newline="\n")
        print(f"{name}: {len(text.splitlines())} lines")


if __name__ == "__main__":
    main()
