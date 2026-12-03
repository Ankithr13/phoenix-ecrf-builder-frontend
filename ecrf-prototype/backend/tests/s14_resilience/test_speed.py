"""Speed guards for the code that runs on every keystroke or every row.

The limits are loose on purpose: they catch a change that makes something
ten times slower, not noise between machines. With pytest-benchmark
installed the same functions are also measured (`pytest -m perf
--benchmark-only`)."""

import time
from types import SimpleNamespace

import pytest
from ecrf_testkit import builders, libs

from ecrf import derive, ingest, verify
from ecrf.api import data
from ecrf.checks import engine

pytestmark = [pytest.mark.perf, pytest.mark.unit]

TEXT = "\n".join(builders.protocol_text(seed) for seed in range(40))     # about a 40-page protocol
QUOTE = builders.SENTENCES[3]
FIELD = builders.number("Weight", 2, 300, "kg")
CHECK = SimpleNamespace(code="EC-006", type="range", logic={"min": 60, "max": 250}, field_ids=["f"], message="m",
                        severity="soft")
CTX = engine.Context(answers={"f": [engine.Answer(120, "value", r) for r in (1, 2, 3)]})


def fastest(fn, repeat: int = 5, loops: int = 1) -> float:
    """Seconds for one call: the best of `repeat` timings of `loops` calls."""
    best = float("inf")
    for _ in range(repeat):
        start = time.perf_counter()
        for _ in range(loops):
            fn()
        best = min(best, (time.perf_counter() - start) / loops)
    return best


CASES = {
    "validate one value": (lambda: data.validate(FIELD, "70.5"), 200, 0.0005),
    "evaluate one edit check": (lambda: engine.evaluate(CHECK, CTX), 200, 0.0005),
    "compute derived values": (lambda: derive.compute({"weight": (70.5, "kg"), "height": (175.0, "cm"),
                                                       "sbp": (120.0, "mmHg"), "dbp": (80.0, "mmHg")}), 200, 0.001),
    "normalise a protocol": (lambda: ingest.normalise(TEXT), 3, 0.5),
    "split a protocol into sections": (lambda: ingest.split_sections(TEXT, lambda _o: 1), 3, 0.5),
    "locate one quote in a protocol": (lambda: verify.locate(QUOTE, TEXT), 3, 1.0),
}


@pytest.mark.parametrize("name", sorted(CASES))
def test_is_fast_enough(name):
    fn, loops, limit = CASES[name]
    took = fastest(fn, loops=loops)
    assert took < limit, f"{name} took {took * 1000:.3f} ms; the guard is {limit * 1000:.1f} ms"


@pytest.mark.parametrize("name", sorted(CASES))
def test_measured(name, request):
    libs.need("pytest_benchmark")
    benchmark = request.getfixturevalue("benchmark")
    benchmark(CASES[name][0])


def test_locating_a_quote_scales_with_the_protocol_not_worse():
    short, long_ = "\n".join(builders.protocol_text(s) for s in range(5)), TEXT
    a = fastest(lambda: verify.locate(QUOTE, short), repeat=3)
    b = fastest(lambda: verify.locate(QUOTE, long_), repeat=3)
    assert b < max(a, 1e-4) * (len(long_) / len(short)) * 6, "eight times the text took far more than eight times as long"


@pytest.mark.api
def test_a_page_of_reads_is_quick(seeded_world):
    w = seeded_world
    dm = w.as_("data_manager")
    for path, limit in ((f"/api/protocols/{w.pid}/data", 2.0), (f"/api/dashboard/{w.pid}", 3.0),
                        (f"/api/dashboard/{w.pid}/page-status", 2.0), ("/api/queries", 1.0)):
        took = fastest(lambda path=path: dm.get(path), repeat=2)
        assert took < limit, f"GET {path} took {took:.2f} s"
