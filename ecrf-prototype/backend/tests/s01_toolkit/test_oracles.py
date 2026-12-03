"""The oracles are checked against values worked by hand or taken from the
published definitions, never against the application."""

import math
from decimal import Decimal

import pytest
from ecrf_testkit import oracles as o

pytestmark = pytest.mark.unit


@pytest.mark.parametrize("x,places,expected", [
    ("24.5", 0, "25"), ("25.5", 0, "26"), ("-2.5", 0, "-2"), ("-3.5", 0, "-3"), ("0.5", 0, "1"),
    ("-0.5", 0, "0"), ("2.25", 1, "2.3"), ("2.35", 1, "2.4"), ("-2.25", 1, "-2.2"), ("1.005", 2, "1.01"),
    ("24.44", 1, "24.4"), ("24.45", 1, "24.5"), ("0", 0, "0"), ("-0.04", 1, "0.0"), ("99.95", 1, "100.0"),
])
def test_round_half_up(x, places, expected):
    assert o.round_half_up(x, places) == Decimal(expected)


def test_decimal_from_float_is_what_was_typed():
    assert o.D(70.1) == Decimal("70.1")
    assert o.D(Decimal("1.5")) == Decimal("1.5")


@pytest.mark.parametrize("weight,height,expected", [
    (70, 175, "22.9"), (80, 180, "24.7"), (50, 150, "22.2"), (100, 200, "25.0"), (120, 160, "46.9"),
    (45.5, 152.4, "19.6"), (2, 50, "8.0"),
])
def test_bmi_by_hand(weight, height, expected):
    assert o.bmi(weight, height) == Decimal(expected)


def test_bmi_units():
    assert o.bmi(154.324, 175, "lb") == o.bmi(70, 175)
    assert o.bmi(70, 1.75, None, "m") == o.bmi(70, 175)
    assert o.bmi(70, 68.8976, None, "in") == o.bmi(70, 175)
    assert o.bmi(0, 175) is None and o.bmi(70, 0) is None


@pytest.mark.parametrize("weight,height,expected", [(70, 175, "1.84"), (80, 180, "2.00"), (100, 200, "2.36"),
                                                    (3.6, 50, "0.22")])
def test_bsa_mosteller_by_hand(weight, height, expected):
    assert o.bsa(weight, height) == Decimal(expected)


@pytest.mark.parametrize("sbp,dbp,mean,pulse", [(120, 80, "93.3", "40.0"), (140, 90, "106.7", "50.0"),
                                                (90, 60, "70.0", "30.0"), (100, 100, "100.0", "0.0"),
                                                (181, 99, "126.3", "82.0")])
def test_pressures_by_hand(sbp, dbp, mean, pulse):
    assert o.mean_arterial_pressure(sbp, dbp) == Decimal(mean)
    assert o.pulse_pressure(sbp, dbp) == Decimal(pulse)


def test_pressures_in_kpa_are_converted_first():
    assert abs(o.to_mmhg(16, "kPa") - Decimal("120.01")) < Decimal("0.01")
    assert o.pulse_pressure(16, 10, "kPa", "kPa") == Decimal("45.0")


@pytest.mark.parametrize("qt,rr,hr,expected", [
    (400, 1000, None, 400), (400, None, 60, 400), (400, 800, None, 431), (360, None, 100, 427),
    (450, 1200, None, 423), (0.4, 1, None, 4),
])
def test_qtcf_by_hand(qt, rr, hr, expected):
    assert o.qtcf(qt, rr, hr) == expected


def test_qtcf_units_and_missing_inputs():
    assert o.qtcf(0.4, 0.8, None, "s", "s") == 431
    assert o.qtcf(400) is None
    assert o.qtcf(400, hr=0) is None
    assert o.qtcf(400, rr=0) is None
    assert o.qtcf(400, rr=1000, hr=30) == 400, "RR wins over HR"


@pytest.mark.parametrize("x", [0.001, 0.5, 1, 8, 27, 1.728, 1000])
def test_cube_root(x):
    assert abs(float(o._cube_root(Decimal(str(x)))) ** 3 - x) < 1e-9


@pytest.mark.parametrize("creatinine,age,sex,expected", [
    # Worked from the CKD-EPI 2021 equation.
    (1.0, 50, "Male", 92), (1.0, 50, "Female", 69), (0.7, 30, "Female", 119), (0.9, 30, "Male", 118),
    (2.0, 70, "Male", 35), (0.5, 25, "Female", 133),
])
def test_egfr_by_hand(creatinine, age, sex, expected):
    kappa, alpha = (0.7, -0.241) if sex == "Female" else (0.9, -0.302)
    r = creatinine / kappa
    by_hand = 142 * min(r, 1) ** alpha * max(r, 1) ** -1.2 * 0.9938 ** age * (1.012 if sex == "Female" else 1)
    assert o.egfr_ckd_epi_2021(creatinine, age, sex) == math.floor(by_hand + 0.5) == expected


def test_egfr_refuses_what_it_cannot_compute():
    assert o.egfr_ckd_epi_2021(1.0, 50, "Other") is None
    assert o.egfr_ckd_epi_2021(0, 50, "Male") is None
    assert o.egfr_ckd_epi_2021(1.0, 0, "Male") is None
    assert o.egfr_ckd_epi_2021(1.0, 130, "Male") is None
    assert o.egfr_ckd_epi_2021(88.42, 50, "Male", "umol/L") == o.egfr_ckd_epi_2021(1.0, 50, "Male")


def test_derived_collects_what_it_can():
    out = o.derived({"weight": 70, "height": 175, "sbp": 120, "dbp": 80, "qt": 400, "hr": 60, "creat": 1.0,
                     "birth_year": 1976, "consent_date": 2026}, birth_year=1976, sex="Male", year=2026)
    assert out == {"bmi": 22.9, "bsa": 1.84, "map": 93.3, "pulse_pressure": 40.0, "qtcf": 400.0, "egfr": 92.0,
                   "age_at_consent": 50.0}
    assert o.derived({"weight": 70}) == {}
    assert o.derived({"weight": (154.324, "lb"), "height": (1.75, "m")})["bmi"] == 22.9


class TestStatistics:
    xs = (2.0, 4.0, 4.0, 4.0, 5.0, 5.0, 7.0, 9.0)

    def test_summary(self):
        s = o.summary(self.xs)
        assert s["n"] == 8 and s["mean"] == 5.0 and s["median"] == 4.5 and s["min"] == 2.0 and s["max"] == 9.0
        assert abs(s["sd"] - math.sqrt(32 / 7)) < 1e-12

    def test_single_value_has_no_sd(self):
        assert o.summary([3.0])["sd"] is None

    def test_quantiles(self):
        assert o.quantile_linear([1, 2, 3, 4], 0.5) == 2.5
        assert o.quantile_linear([1, 2, 3, 4], 0.25) == 1.75
        assert o.quantile_linear([1, 2, 3, 4], 0) == 1 and o.quantile_linear([1, 2, 3, 4], 1) == 4

    def test_paired_t(self):
        r = o.paired_t([10, 12, 14, 16], [11, 14, 15, 20])
        assert r["n"] == 4 and r["df"] == 3 and r["mean_change"] == 2.0
        assert abs(r["sd"] - math.sqrt(2)) < 1e-12
        assert abs(r["t"] - 2 / (math.sqrt(2) / 2)) < 1e-12

    def test_paired_t_needs_equal_lengths(self):
        with pytest.raises(ValueError):
            o.paired_t([1, 2], [1])

    def test_welch(self):
        r = o.welch_t([1, 2, 3, 4, 5], [2, 4, 6, 8, 10])
        assert abs(r["t"] - (-3 / math.sqrt(2.5 / 5 + 10 / 5))) < 1e-12
        assert 5 < r["df"] < 8

    @pytest.mark.parametrize("part,whole,expected", [(1, 3, 33.3), (2, 3, 66.7), (0, 5, 0.0), (5, 5, 100.0),
                                                     (1, 0, 0.0), (1, 8, 12.5), (1, 16, 6.3)])
    def test_percent(self, part, whole, expected):
        assert o.percent(part, whole) == expected


@pytest.mark.parametrize("a,b,d", [("", "", 0), ("a", "", 1), ("kitten", "sitting", 3), ("flaw", "lawn", 2),
                                   ("abc", "abc", 0), ("abc", "acb", 2), ("systolic", "diastolic", 3)])
def test_levenshtein(a, b, d):
    assert o.levenshtein(a, b) == d == o.levenshtein(b, a)


def test_contains_verbatim_ignores_case_and_spacing():
    assert o.contains_verbatim("Blood  pressure\nwill be MEASURED", "pressure will be measured")
    assert not o.contains_verbatim("Blood pressure", "heart rate")
