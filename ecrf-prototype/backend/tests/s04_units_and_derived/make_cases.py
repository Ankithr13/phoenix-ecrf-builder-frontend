"""Writes the case tables in cases/.

    python tests/s04_units_and_derived/make_cases.py

conversions.jsonl  a value in one unit and the same quantity in another
derived.jsonl      inputs and every value that follows from them

Expected answers come from exact fractions (conversions) and from the
Decimal formulas in ecrf_testkit.oracles (derived values). Neither imports
the code under test.
"""

import json
import random
import sys
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent))

from ecrf_testkit import oracles  # noqa: E402

CASES = HERE / "cases"

# Each unit as an exact multiple of the first unit in its group.
LINEAR = {
    "mass": {"kg": "1", "g": "1/1000", "mg": "1/1000000", "lb": "45359237/100000000",
             "oz": "28349523125/1000000000000", "st": "635029318/100000000"},
    "length": {"cm": "1", "m": "100", "mm": "1/10", "in": "254/100", "ft": "3048/100"},
    "time": {"s": "1", "ms": "1/1000", "min": "60", "h": "3600", "day": "86400", "week": "604800"},
    "volume": {"mL": "1", "L": "1000", "dL": "100", "uL": "1/1000"},
    "mass_concentration": {"g/L": "1", "g/dL": "10", "mg/dL": "1/100", "mg/L": "1/1000", "ug/dL": "1/100000",
                           "ng/mL": "1/1000000"},
    "molar_concentration": {"mmol/L": "1", "umol/L": "1/1000", "nmol/L": "1/1000000", "mol/L": "1000"},
    "fraction": {"fraction": "1", "%": "1/100"},
}
VALUES = {
    "mass": ["0", "1", "2.5", "70", "70.1", "154.3", "300"],
    "length": ["0", "1", "50", "152.4", "175", "68.9", "250"],
    "time": ["0", "1", "30", "400", "1000", "0.4", "86400"],
    "volume": ["0", "1", "5", "250", "0.5", "1500"],
    "mass_concentration": ["0", "1", "0.9", "14", "100", "180"],
    "molar_concentration": ["0", "1", "5.5", "88.42", "0.07", "140"],
    "fraction": ["0", "0.5", "1", "7", "98", "100"],
}
PRESSURE_KPA_PER_MMHG = Fraction("0.133322387415")
ANALYTE_FACTORS = {  # conventional unit, SI unit, conventional x factor = SI
    "glucose": ("mg/dL", "mmol/L", "0.0555"), "cholesterol": ("mg/dL", "mmol/L", "0.02586"),
    "triglycerides": ("mg/dL", "mmol/L", "0.01129"), "urea nitrogen": ("mg/dL", "mmol/L", "0.357"),
    "calcium": ("mg/dL", "mmol/L", "0.2495"), "magnesium": ("mg/dL", "mmol/L", "0.4114"),
    "phosphate": ("mg/dL", "mmol/L", "0.3229"), "uric acid": ("mg/dL", "umol/L", "59.48"),
    "creatinine": ("mg/dL", "umol/L", "88.42"), "bilirubin": ("mg/dL", "umol/L", "17.1"),
    "haemoglobin": ("g/dL", "mmol/L", "0.6206"),
}
ANALYTE_VALUES = {"glucose": ["70", "99", "126", "180"], "cholesterol": ["150", "200", "240"],
                  "triglycerides": ["100", "150", "500"], "urea nitrogen": ["7", "20", "60"],
                  "calcium": ["8.5", "10.2"], "magnesium": ["1.7", "2.2"], "phosphate": ["2.5", "4.5"],
                  "uric acid": ["3.5", "7.2"], "creatinine": ["0.6", "1", "1.3", "5"],
                  "bilirubin": ["0.3", "1.2", "12"], "haemoglobin": ["8", "12", "14", "17.5"]}


def half_up(x: Fraction, places: int = 4) -> float:
    scale = 10 ** places
    n = (x * scale + Fraction(1, 2))
    return float(Decimal(n.numerator // n.denominator) / scale)


def edge(x: Fraction, places: int = 4) -> bool:
    """Within a hair of a rounding boundary, where a correct float
    implementation may land on the other side."""
    scaled = x * 10 ** places
    frac = scaled - (scaled.numerator // scaled.denominator)
    return abs(frac - Fraction(1, 2)) < Fraction(1, 10 ** 6)


def conversion_cases() -> list[dict]:
    rows = []

    def add(value, src, dst, exact: Fraction, analyte=None):
        rows.append({"value": value, "from": src, "to": dst, "analyte": analyte, "expected": half_up(exact),
                     "edge": edge(exact)})

    for group, units in LINEAR.items():
        for src, f_src in units.items():
            for dst, f_dst in units.items():
                for value in VALUES[group]:
                    add(value, src, dst, Fraction(value) * Fraction(f_src) / Fraction(f_dst))
    for value in ["0", "60", "80", "120", "140", "250"]:
        add(value, "mmHg", "kPa", Fraction(value) * PRESSURE_KPA_PER_MMHG)
        add(value, "mmHg", "mmHg", Fraction(value))
    for value in ["0", "8", "10.7", "16", "18.7", "33.3"]:
        add(value, "kPa", "mmHg", Fraction(value) / PRESSURE_KPA_PER_MMHG)
    for value in ["-40", "0", "35", "36.6", "37", "38.5", "41", "100"]:
        c = Fraction(value)
        add(value, "C", "F", c * 9 / 5 + 32)
        add(value, "C", "K", c + Fraction("273.15"))
        add(value, "C", "C", c)
    for value in ["-40", "32", "95", "98.6", "100.4", "104", "212"]:
        f = Fraction(value)
        add(value, "F", "C", (f - 32) * 5 / 9)
        add(value, "F", "K", (f - 32) * 5 / 9 + Fraction("273.15"))
    for value in ["0", "273.15", "310.15", "373.15"]:
        add(value, "K", "C", Fraction(value) - Fraction("273.15"))
    for analyte, (conv, si, factor) in ANALYTE_FACTORS.items():
        for value in ANALYTE_VALUES[analyte]:
            add(value, conv, si, Fraction(value) * Fraction(factor), analyte)
            si_value = str(half_up(Fraction(value) * Fraction(factor), 2))
            add(si_value, si, conv, Fraction(si_value) / Fraction(factor), analyte)
    return rows


# ---------------------------------------------------------------- derived

def _differs_nearby(compute, *args) -> bool:
    """True when a relative nudge of one part in a billion to any input
    changes the rounded answer: the case sits on a rounding boundary."""
    base = compute(*args)
    for i, a in enumerate(args):
        for factor in (Decimal("1.000000001"), Decimal("0.999999999")):
            nudged = list(args)
            nudged[i] = Decimal(str(a)) * factor
            if compute(*nudged) != base:
                return True
    return False


def derived_cases() -> list[dict]:
    rng = random.Random(404)
    rows = []

    def one_decimal(lo, hi):
        return float(Decimal(rng.randint(lo * 10, hi * 10)) / 10)

    for _ in range(900):
        w, h = one_decimal(30, 200), one_decimal(120, 210)
        rows.append({"inputs": {"weight": [w, "kg"], "height": [h, "cm"]},
                     "expected": {"bmi": float(oracles.bmi(w, h)), "bsa": float(oracles.bsa(w, h))},
                     "edge": _differs_nearby(oracles.bmi, w, h) or _differs_nearby(oracles.bsa, w, h)})
    for _ in range(250):
        w, h = one_decimal(70, 400), one_decimal(48, 80)
        rows.append({"inputs": {"weight": [w, "lb"], "height": [h, "in"]},
                     "expected": {"bmi": float(oracles.bmi(w, h, "lb", "in")), "bsa": float(oracles.bsa(w, h, "lb", "in"))},
                     "edge": True})   # unit factors are not exact in binary; allow the last digit
    for _ in range(700):
        d = rng.randint(40, 120)
        s = d + rng.randint(0, 120)
        rows.append({"inputs": {"sbp": [s, "mmHg"], "dbp": [d, "mmHg"]},
                     "expected": {"map": float(oracles.mean_arterial_pressure(s, d)),
                                  "pulse_pressure": float(oracles.pulse_pressure(s, d))},
                     "edge": _differs_nearby(oracles.mean_arterial_pressure, s, d)})
    for _ in range(500):
        qt, hr = rng.randint(280, 600), rng.randint(40, 180)
        rows.append({"inputs": {"qt": [qt, "ms"], "hr": [hr, None]},
                     "expected": {"qtcf": float(oracles.qtcf(qt, hr=hr))},
                     "edge": _differs_nearby(lambda q, r: oracles.qtcf(q, hr=r), qt, hr)})
    for _ in range(400):
        qt, rr = rng.randint(280, 600), rng.randint(350, 1500)
        rows.append({"inputs": {"qt": [qt, "ms"], "rr": [rr, "ms"]},
                     "expected": {"qtcf": float(oracles.qtcf(qt, rr=rr))},
                     "edge": _differs_nearby(lambda q, r: oracles.qtcf(q, rr=r), qt, rr)})
    for _ in range(700):
        cr = float(Decimal(rng.randint(30, 800)) / 100)
        birth_year, sex = rng.randint(1936, 2006), rng.choice(["Female", "Male"])
        age = 2026 - birth_year
        rows.append({"inputs": {"creat": [cr, "mg/dL"]}, "birth_year": birth_year, "sex": sex, "year": 2026,
                     "expected": {"egfr": float(oracles.egfr_ckd_epi_2021(cr, age, sex))},
                     "edge": _differs_nearby(lambda c, age=age, sex=sex: oracles.egfr_ckd_epi_2021(c, age, sex), cr)})
    for _ in range(150):
        by, cy = rng.randint(1930, 2008), rng.randint(2009, 2027)
        rows.append({"inputs": {"birth_year": [by, None], "consent_date": [cy, None]},
                     "expected": {"age_at_consent": float(cy - by)}, "edge": False})
    return rows


TABLES = {"conversions.jsonl": conversion_cases, "derived.jsonl": derived_cases}


def main() -> None:
    CASES.mkdir(exist_ok=True)
    for name, make in TABLES.items():
        rows = make()
        with open(CASES / name, "w", encoding="utf-8", newline="\n") as f:
            for row in rows:
                f.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
        print(f"{name}: {len(rows)} cases, {sum(r['edge'] for r in rows)} on a rounding boundary")


if __name__ == "__main__":
    main()
