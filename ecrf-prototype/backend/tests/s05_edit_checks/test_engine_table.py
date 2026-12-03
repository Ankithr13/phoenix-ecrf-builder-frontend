"""ecrf.checks.engine against the reference evaluator's table."""

from collections import Counter
from types import SimpleNamespace

import pytest
from ecrf_testkit import branch, cases

from ecrf.checks import engine

pytestmark = pytest.mark.unit

ROWS = cases.load(__file__, "engine.jsonl")


def run(case):
    check = SimpleNamespace(code="T-1", type=case["type"], logic=case["logic"], field_ids=case["field_ids"],
                            message="fails", severity="soft")
    ctx = engine.Context(
        answers={fid: [engine.Answer(v, completion, rep) for v, completion, rep in given]
                 for fid, given in case["answers"].items()},
        visit_of=case["visit_of"], visit_order=case["visit_order"])
    return check, ctx


EVERY_FAILURE = branch.has(engine, "evaluate_all")


def evaluate_all(check, ctx):
    """Every failure where the engine reports them all; the first one where it reports one."""
    if EVERY_FAILURE:
        return engine.evaluate_all(check, ctx)
    first = engine.evaluate(check, ctx)
    return [first] if first else []


@pytest.mark.parametrize("case", ROWS, ids=cases.ids(ROWS, "type", "note"))
def test_engine(case):
    check, ctx = run(case)
    expected = case["expected"] if EVERY_FAILURE else case["expected_first_values_only"]
    hits = evaluate_all(check, ctx)
    assert [[h.field_id, h.repeat] for h in hits] == expected
    first = engine.evaluate(check, ctx)
    assert (first is None) == (not expected)
    if first:
        assert (first.code, first.message, first.severity) == ("T-1", "fails", "soft")
        assert [first.field_id, first.repeat] == expected[0]


def test_tables_are_current():
    cases.assert_current(__file__, cases.generator(__file__).TABLES)


def test_every_type_is_covered_with_passes_and_failures():
    by_type = Counter((r["type"], bool(r["expected"])) for r in ROWS)
    for kind in engine.TYPES:
        if kind == "manual":
            assert by_type[(kind, False)] > 0 and by_type[(kind, True)] == 0
        else:
            assert by_type[(kind, True)] >= 10 and by_type[(kind, False)] >= 10, kind


@branch.skip_unless(branch.has(engine, "OPERATORS"), "engine.OPERATORS")
def test_every_operator_is_covered():
    used = {r["logic"].get("op") for r in ROWS}
    for ops in engine.OPERATORS.values():
        assert set(ops) <= used


@pytest.mark.parametrize("case", ROWS[::7], ids=cases.ids(ROWS[::7], "type"))
def test_evaluation_never_changes_the_answers(case):
    check, ctx = run(case)
    before = {k: list(v) for k, v in ctx.answers.items()}
    evaluate_all(check, ctx)
    evaluate_all(check, ctx)
    assert ctx.answers == before


@pytest.mark.parametrize("case", ROWS[::7], ids=cases.ids(ROWS[::7], "type"))
def test_evaluation_is_repeatable(case):
    check, ctx = run(case)
    assert evaluate_all(check, ctx) == evaluate_all(check, ctx)


def test_an_unknown_type_passes_rather_than_crashes():
    check = SimpleNamespace(code="X", type="telepathy", logic={}, field_ids=["a"], message="m", severity="soft")
    assert evaluate_all(check, engine.Context()) == [] and engine.evaluate(check, engine.Context()) is None


def test_evaluators_cover_every_type_but_manual():
    assert set(engine.EVALUATORS) == set(engine.TYPES) - {"manual"}
