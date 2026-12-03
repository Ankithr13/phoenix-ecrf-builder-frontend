"""The exports of the synthetic study are the files in cases/."""

import pytest
from ecrf_testkit import cases

pytestmark = [pytest.mark.unit, pytest.mark.golden, pytest.mark.feature]

BUILT = cases.generator(__file__).build()


@pytest.mark.parametrize("name", sorted(BUILT))
def test_export_matches_the_golden_file(name):
    assert BUILT[name] == cases.read_text(__file__, name), (
        f"cases/{name} differs: if the change is intended run python tests/s12_exports/make_cases.py")


def test_no_golden_file_is_left_over():
    folder = cases.folder(__file__)
    on_disk = {str(p.relative_to(folder)).replace("\\", "/") for p in folder.rglob("*") if p.is_file()}
    assert on_disk == set(BUILT)


def test_building_twice_gives_the_same_bytes():
    assert cases.generator(__file__).build() == BUILT
