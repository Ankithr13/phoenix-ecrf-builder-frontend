"""The tables in cases/ are exactly what make_cases.py writes."""

import pytest
from ecrf_testkit import cases

pytestmark = pytest.mark.unit


def test_tables_are_current():
    gen = cases.generator(__file__)
    cases.assert_current(__file__, gen.TABLES)


def test_generator_is_deterministic():
    gen = cases.generator(__file__)
    for name, make in gen.TABLES.items():
        assert make() == make(), name
