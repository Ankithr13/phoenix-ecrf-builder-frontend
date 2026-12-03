"""Writes the golden exports of the synthetic study in study.py.

    python tests/s12_exports/make_cases.py

cases/study.odm.xml   the ODM-XML export
cases/sdtm/<dm>.csv   one SDTM-style dataset per domain

Snapshots of the exporter's own output. They show, in review, exactly how a
change to the exporter changes the files a statistician would receive.
The structural tests in test_odm_rules.py are what say the output is right.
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
        tmp = tempfile.mkdtemp(prefix="ecrf-export-")
        os.environ.setdefault("DATABASE_URL", f"sqlite:///{tmp}/export.db")
        os.environ.setdefault("ECRF_UPLOAD_DIR", f"{tmp}/uploads")
    for p in (str(BACKEND), str(BACKEND / "tests")):
        if p not in sys.path:
            sys.path.insert(0, p)
    from ecrf import export
    from s12_exports import study
    draft, values = study.draft(), study.values()
    files = {"study.odm.xml": export.to_xml(export.build_odm(study.STUDY_NAME, study.STUDY_OID, draft, values,
                                                             study.CREATED))}
    for domain, rows in export.build_sdtm(study.STUDY_OID, draft, values).items():
        files[f"sdtm/{domain.lower()}.csv"] = export.to_csv(rows)
    return files


def main() -> None:
    for name, text in build().items():
        path = CASES / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")
        print(f"{name}: {len(text.splitlines())} lines")


if __name__ == "__main__":
    main()
