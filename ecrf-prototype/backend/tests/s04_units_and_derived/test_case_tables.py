"""The tables in cases/ are exactly what make_cases.py writes."""

import pytest
from ecrf_testkit import cases

pytestmark = pytest.mark.unit


def test_tables_are_current():
    cases.assert_current(__file__, cases.generator(__file__).TABLES)
