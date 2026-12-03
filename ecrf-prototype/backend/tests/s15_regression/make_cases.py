"""Writes the regression snapshots of the seeded sample study.

    python tests/s15_regression/make_cases.py

The sample protocol, the mock extraction and the seeded patients are all
deterministic, so the same code always produces the same study. These files
are that study as text: every value, the locked form, the edit checks, the
listings, the page status, what each role may do, and the text of the PDFs.

They are snapshots of the application's own output. A change that alters
what a site or a sponsor would see shows up in review as a change here.
"""

import os
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).parent
BACKEND = HERE.parents[1]
CASES = HERE / "cases"


def build() -> dict[str, str]:
    if "ecrf" not in sys.modules:
        tmp = tempfile.mkdtemp(prefix="ecrf-regression-")
        os.environ.setdefault("DATABASE_URL", f"sqlite:///{tmp}/regression.db")
        os.environ.setdefault("ECRF_BACKEND", "mock")
        os.environ.setdefault("ECRF_CONTEXT", "auto")
        os.environ.setdefault("ECRF_UPLOAD_DIR", f"{tmp}/uploads")
    for p in (str(BACKEND), str(BACKEND / "tests")):
        if p not in sys.path:
            sys.path.insert(0, p)
    from ecrf_testkit import worlds

    from ecrf.storage import migrate
    from s15_regression import snapshot
    migrate.upgrade_head()
    with worlds.approved() as w:
        return snapshot.everything(w)


def main() -> None:
    total = 0
    for name, text in build().items():
        path = CASES / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")
        total += len(text.splitlines())
    print(f"snapshots written: {total} lines")


if __name__ == "__main__":
    main()
