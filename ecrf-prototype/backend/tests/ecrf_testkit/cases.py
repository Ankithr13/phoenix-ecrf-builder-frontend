"""Reading the case tables that sit beside the tests.

A table is a JSON-lines file: one case per line, so a diff shows exactly
which cases changed. Each suite keeps its tables in `cases/` together with
the script that wrote them.

    ROWS = cases.load(__file__, "quotes.jsonl")

    @pytest.mark.parametrize("case", ROWS, ids=cases.ids(ROWS, "kind"))
    def test_quote(case): ...
"""

import csv
import importlib.util
import json
from pathlib import Path


def folder(test_file: str) -> Path:
    return Path(test_file).parent / "cases"


def load(test_file: str, name: str) -> list[dict]:
    path = folder(test_file) / name
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def load_csv(test_file: str, name: str) -> list[dict]:
    with open(folder(test_file) / name, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def read_text(test_file: str, name: str) -> str:
    return (folder(test_file) / name).read_text(encoding="utf-8")


def read_json(test_file: str, name: str):
    return json.loads(read_text(test_file, name))


def ids(rows: list[dict], *keys: str) -> list[str]:
    """Short, unique test ids: the row number and the chosen columns."""
    return [f"{i:04d}-" + "-".join(str(r.get(k, ""))[:24].replace(" ", "_") for k in keys) for i, r in enumerate(rows)]


def generator(test_file: str, module: str = "make_cases"):
    """The suite's generator script, imported by path. Used to check that
    the tables in the repository are what the script produces."""
    path = Path(test_file).parent / f"{module}.py"
    spec = importlib.util.spec_from_file_location(f"_{Path(test_file).parent.name}_{module}", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def dumps(rows: list[dict]) -> str:
    return "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows)


def assert_current(test_file: str, tables: dict, module: str = "make_cases") -> None:
    """Every table on disk equals what its generator returns now."""
    for name, make in tables.items():
        on_disk = read_text(test_file, name)
        assert on_disk == dumps(make()), (
            f"cases/{name} is out of date: run python {Path(test_file).parent.name}/{module}.py and commit the result")
