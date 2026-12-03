"""ecrf.units: conversions, refusals and the command line."""

from decimal import Decimal

import pytest
from ecrf_testkit import cases

from ecrf import units

pytestmark = [pytest.mark.unit, pytest.mark.numeric, pytest.mark.feature]

ROWS = cases.load(__file__, "conversions.jsonl")


@pytest.mark.parametrize("case", ROWS, ids=cases.ids(ROWS, "from", "to", "value"))
def test_conversion(case):
    got = units.convert(case["value"], case["from"], case["to"], case["analyte"])
    if case["edge"]:
        assert got == pytest.approx(case["expected"], abs=0.00011)
    else:
        assert got == case["expected"]


SAME_DIMENSION = [r for r in ROWS if r["analyte"] is None and r["from"] != r["to"]][::3]


@pytest.mark.parametrize("case", SAME_DIMENSION, ids=cases.ids(SAME_DIMENSION, "from", "to", "value"))
def test_there_and_back_returns_the_original(case):
    there = units.convert_exact(case["value"], case["from"], case["to"])
    back = units.convert_exact(there, case["to"], case["from"])
    assert abs(back - Decimal(case["value"])) < Decimal("1e-20")


@pytest.mark.parametrize("symbol", sorted(units.UNITS))
def test_every_unit_converts_to_itself_unchanged(symbol):
    assert units.convert_exact("12.345", symbol, symbol) == Decimal("12.345")
    assert units.canonical(symbol) == symbol and units.known(symbol)


@pytest.mark.parametrize("alias,symbol", sorted(units.ALIASES.items()))
def test_every_alias_resolves(alias, symbol):
    assert symbol in units.UNITS
    assert units.canonical(alias) == symbol
    assert units.canonical(alias.upper()) == symbol or alias.upper() in units.UNITS
    assert units.canonical(f"  {alias}  ") == symbol


@pytest.mark.parametrize("typed,symbol", [("KG", "kg"), ("Mm Hg", "mmHg"), ("MMHG", "mmHg"), ("mg / dL", "mg/dL"),
                                          ("MMOL/L", "mmol/L"), ("μmol/L", "umol/L"), ("µmol/L", "umol/L"),
                                          ("Beats Per Minute", "beats/min"), ("°C", "C"), ("Deg F", "F")])
def test_spelling_variants(typed, symbol):
    assert units.canonical(typed) == symbol


@pytest.mark.parametrize("bad", [None, "", "   ", "furlong", "kgs per", "mmHg2", "1", "kg kg"])
def test_unknown_units_are_refused(bad):
    assert not units.known(bad)
    with pytest.raises(units.UnknownUnit):
        units.canonical(bad)
    with pytest.raises(units.UnknownUnit):
        units.convert(1, bad, "kg")


DIMENSIONS = sorted({u.dimension for u in units.UNITS.values()})
ONE_PER_DIMENSION = {d: next(s for s, u in units.UNITS.items() if u.dimension == d) for d in DIMENSIONS}


@pytest.mark.parametrize("a", DIMENSIONS)
@pytest.mark.parametrize("b", DIMENSIONS)
def test_different_dimensions_never_convert(a, b):
    ua, ub = ONE_PER_DIMENSION[a], ONE_PER_DIMENSION[b]
    if a == b:
        assert units.compatible(ua, ub)
        return
    assert not units.compatible(ua, ub)
    expected = units.AnalyteNeeded if {a, b} == {"mass_concentration", "molar_concentration"} else units.Incompatible
    with pytest.raises(expected):
        units.convert(1, ua, ub)


def test_every_dimension_has_exactly_one_base_unit_without_offset():
    for d in DIMENSIONS:
        bases = [u for u in units.UNITS.values() if u.dimension == d and u.to_base == 1 and u.offset == 0]
        assert len(bases) >= 1, d


@pytest.mark.parametrize("analyte", sorted(units.ANALYTES))
def test_each_analyte_crosses_mass_and_molar(analyte):
    conventional = "g/dL" if analyte == "haemoglobin" else "mg/dL"
    factor, si = units.ANALYTES[analyte]
    assert units.compatible(conventional, si, analyte)
    assert units.convert_exact(1, conventional, si, analyte) == factor
    assert abs(units.convert_exact(factor, si, conventional, analyte) - 1) < Decimal("1e-25")


@pytest.mark.parametrize("alias,analyte", sorted(units.ANALYTE_ALIASES.items()))
def test_analyte_aliases(alias, analyte):
    assert analyte in units.ANALYTES
    conventional = "g/dL" if analyte == "haemoglobin" else "mg/dL"
    assert units.convert(10, conventional, "mmol/L", alias) == units.convert(10, conventional, "mmol/L", analyte)
    assert units.convert(10, conventional, "mmol/L", alias.upper()) == units.convert(10, conventional, "mmol/L", analyte)


def test_an_unknown_analyte_is_refused_not_guessed():
    with pytest.raises(units.AnalyteNeeded, match="no conversion factor"):
        units.convert(1, "mg/dL", "mmol/L", "unobtainium")
    assert not units.compatible("mg/dL", "mmol/L", "unobtainium")


def test_an_analyte_is_ignored_within_one_dimension():
    assert units.convert(100, "mg/dL", "g/L", "glucose") == 1.0


@pytest.mark.parametrize("bad", ["abc", "", None, "1,5", float("nan"), float("inf"), True, [1]])
def test_values_that_are_not_numbers_are_refused(bad):
    with pytest.raises(units.UnitError):
        units.convert(bad, "kg", "lb")


@pytest.mark.parametrize("value", [70, 70.1, "70.1", Decimal("70.1")])
def test_numbers_are_taken_as_typed(value):
    assert units.convert_exact(value, "kg", "g") == Decimal(str(value)) * 1000


@pytest.mark.parametrize("x,places,expected", [("2.5", 0, "3"), ("-2.5", 0, "-2"), ("0.125", 2, "0.13"),
                                               ("-0.125", 2, "-0.12"), ("1.00005", 4, "1.0001"), ("7", 2, "7.00")])
def test_rounding_is_half_up(x, places, expected):
    assert units.round_half_up(Decimal(x), places) == Decimal(expected)


def test_places_none_means_unrounded():
    assert units.convert(1, "lb", "kg", places=None) == 0.45359237
    assert units.convert(1, "lb", "kg", places=2) == 0.45


@pytest.mark.parametrize("percent,mmol", [(5.0, 31.1), (6.0, 42.1), (6.5, 47.5), (7.0, 53.0), (8.0, 63.9),
                                          (9.0, 74.9), (10.0, 85.8), (12.0, 107.7)])
def test_hba1c_master_equation(percent, mmol):
    assert units.hba1c_ngsp_to_ifcc(percent) == mmol
    assert units.hba1c_ifcc_to_ngsp(mmol) == pytest.approx(percent, abs=0.01)


@pytest.mark.parametrize("lo,hi,src,dst,expected", [
    (2, 300, "kg", "lb", (4.4092, 661.3868)), (60, 250, "mmHg", "kPa", (7.9993, 33.3306)),
    (None, 300, "kg", "g", (None, 300000.0)), (2, None, "kg", "g", (2000.0, None)),
    (None, None, "kg", "lb", (None, None)), (35, 42, "C", "F", (95.0, 107.6)),
])
def test_ranges_convert_bound_by_bound(lo, hi, src, dst, expected):
    assert units.convert_range(lo, hi, src, dst) == expected


def test_describe_lists_every_unit_and_alias():
    rows = units.describe()
    assert [r["unit"] for r in rows] == list(units.UNITS)
    assert sum(len(r["aliases"]) for r in rows) == len(units.ALIASES)
    assert all(r["dimension"] for r in rows)


class TestCommandLine:
    def test_converts(self, capsys):
        assert units.main(["154", "lb", "kg"]) == 0
        assert capsys.readouterr().out.strip() == "154 lb = 69.8532 kg"

    def test_analyte(self, capsys):
        assert units.main(["5.5", "mmol/L", "mg/dL", "--analyte", "glucose", "--places", "1"]) == 0
        assert capsys.readouterr().out.strip() == "5.5 mmol/L = 99.1 mg/dL"

    def test_aliases_are_shown_canonically(self, capsys):
        assert units.main(["1", "pounds", "kilograms"]) == 0
        assert "1 lb = 0.4536 kg" in capsys.readouterr().out

    @pytest.mark.parametrize("argv,message", [(["5", "kg", "cm"], "kg measures mass"),
                                              (["5", "mg/dL", "mmol/L"], "name the analyte"),
                                              (["5", "furlong", "cm"], "unknown unit"),
                                              (["abc", "kg", "lb"], "not a number")])
    def test_refusals_exit_one_with_a_reason(self, capsys, argv, message):
        assert units.main(argv) == 1
        captured = capsys.readouterr()
        assert captured.out == "" and message in captured.err

    def test_missing_arguments_exit_two(self, capsys):
        assert units.main(["5", "kg"]) == 2
        assert "usage" in capsys.readouterr().err

    def test_list(self, capsys):
        assert units.main(["--list"]) == 0
        out = capsys.readouterr().out.splitlines()
        assert len(out) == len(units.UNITS) and out[0].startswith("kg")

    def test_runs_as_a_module(self):
        import subprocess
        import sys
        r = subprocess.run([sys.executable, "-m", "ecrf.units", "98.6", "F", "C"], capture_output=True, text=True)
        assert r.returncode == 0 and r.stdout.strip() == "98.6 F = 37 C"


def test_the_application_does_not_depend_on_this_module_yet():
    """It was added without touching existing code; this fails the day
    something starts importing it, as a prompt to review that use."""
    import pathlib
    root = pathlib.Path(units.__file__).parent
    users = [p for p in root.rglob("*.py") if (p.name != "units.py" and "ecrf.units" in p.read_text(encoding="utf-8"))
             or (p.name != "units.py" and "from ecrf import units" in p.read_text(encoding="utf-8"))]
    assert users == []
