"""Unit conversion for clinical measurements.

A protocol may state weight in pounds, pressure in kPa or glucose in mg/dL
while the form, the CDASH library or a site's laboratory uses another unit.
This module converts between them with published factors, and refuses,
rather than guesses, when it does not know a unit or when two units measure
different things.

It is a library and a command-line tool. Nothing in the running application
calls it yet, so adding it changes no behaviour:

    python -m ecrf.units 154 lb kg
    python -m ecrf.units 5.5 mmol/L mg/dL --analyte glucose
    python -m ecrf.units --list

Arithmetic is done in Decimal so 70.1 kg is 70.1 and a round trip returns
the number that went in.

Laboratory results in mass units and in molar units differ by the molar
mass of the analyte, so those conversions need `analyte`. Factors are the
conventional ones printed in laboratory handbooks (mg/dL x factor = SI).
"""

import argparse
import re
import sys
from dataclasses import dataclass
from decimal import Decimal, getcontext

getcontext().prec = 34


class UnitError(ValueError):
    """Base class: the conversion was refused."""


class UnknownUnit(UnitError):
    """The unit is not one this module knows."""


class Incompatible(UnitError):
    """The two units measure different things."""


class AnalyteNeeded(UnitError):
    """Mass and molar concentration differ by the analyte's molar mass."""


@dataclass(frozen=True)
class Unit:
    symbol: str           # canonical spelling
    dimension: str
    to_base: Decimal      # multiply to reach the dimension's base unit
    offset: Decimal = Decimal(0)   # added after multiplying (temperature only)


def _u(symbol: str, dimension: str, to_base: str, offset: str = "0") -> Unit:
    return Unit(symbol, dimension, Decimal(to_base), Decimal(offset))


# Base units: kg, cm, mmHg, degrees Celsius, seconds, 1/min, g/L, mmol/L,
# fraction (for percent), mL.
UNITS: dict[str, Unit] = {u.symbol: u for u in [
    _u("kg", "mass", "1"), _u("g", "mass", "0.001"), _u("mg", "mass", "0.000001"),
    _u("lb", "mass", "0.45359237"), _u("oz", "mass", "0.028349523125"), _u("st", "mass", "6.35029318"),
    _u("cm", "length", "1"), _u("m", "length", "100"), _u("mm", "length", "0.1"),
    _u("in", "length", "2.54"), _u("ft", "length", "30.48"),
    _u("mmHg", "pressure", "1"), _u("kPa", "pressure", "7.50061682704"), _u("cmH2O", "pressure", "0.735559240069"),
    _u("C", "temperature", "1"), _u("F", "temperature", "0.5555555555555555555555555555555556",
                                    "-17.77777777777777777777777777777778"),
    _u("K", "temperature", "1", "-273.15"),
    _u("s", "time", "1"), _u("ms", "time", "0.001"), _u("min", "time", "60"), _u("h", "time", "3600"),
    _u("day", "time", "86400"), _u("week", "time", "604800"),
    _u("beats/min", "rate", "1"), _u("breaths/min", "rate", "1"), _u("/min", "rate", "1"), _u("Hz", "rate", "60"),
    _u("g/L", "mass_concentration", "1"), _u("g/dL", "mass_concentration", "10"),
    _u("mg/dL", "mass_concentration", "0.01"), _u("mg/L", "mass_concentration", "0.001"),
    _u("ug/dL", "mass_concentration", "0.00001"), _u("ng/mL", "mass_concentration", "0.000001"),
    _u("mmol/L", "molar_concentration", "1"), _u("umol/L", "molar_concentration", "0.001"),
    _u("nmol/L", "molar_concentration", "0.000001"), _u("mol/L", "molar_concentration", "1000"),
    _u("%", "fraction", "0.01"), _u("fraction", "fraction", "1"),
    _u("mL", "volume", "1"), _u("L", "volume", "1000"), _u("dL", "volume", "100"), _u("uL", "volume", "0.001"),
]}

ALIASES: dict[str, str] = {
    "kilogram": "kg", "kilograms": "kg", "kgs": "kg", "gram": "g", "grams": "g", "milligram": "mg",
    "lbs": "lb", "pound": "lb", "pounds": "lb", "ounce": "oz", "ounces": "oz", "stone": "st",
    "centimetre": "cm", "centimetres": "cm", "centimeter": "cm", "centimeters": "cm", "metre": "m", "metres": "m",
    "meter": "m", "meters": "m", "millimetre": "mm", "millimeter": "mm", "inch": "in", "inches": "in",
    "foot": "ft", "feet": "ft", "mmhg": "mmHg", "mm hg": "mmHg", "kpa": "kPa", "cmh2o": "cmH2O",
    "c": "C", "°c": "C", "degc": "C", "deg c": "C", "celsius": "C", "f": "F", "°f": "F", "degf": "F",
    "deg f": "F", "fahrenheit": "F", "k": "K", "kelvin": "K",
    "sec": "s", "secs": "s", "second": "s", "seconds": "s", "msec": "ms", "millisecond": "ms",
    "milliseconds": "ms", "minute": "min", "minutes": "min", "mins": "min", "hr": "h", "hrs": "h", "hour": "h",
    "hours": "h", "d": "day", "days": "day", "wk": "week", "weeks": "week",
    "bpm": "beats/min", "beat/min": "beats/min", "beats per minute": "beats/min",
    "breath/min": "breaths/min", "breaths per minute": "breaths/min", "hz": "Hz",
    "g/l": "g/L", "g/dl": "g/dL", "mg/dl": "mg/dL", "mg/l": "mg/L", "ug/dl": "ug/dL", "µg/dl": "ug/dL",
    "mcg/dl": "ug/dL", "ng/ml": "ng/mL", "ug/l": "ng/mL", "µg/l": "ng/mL",
    "mmol/l": "mmol/L", "umol/l": "umol/L", "µmol/l": "umol/L", "micromol/l": "umol/L", "nmol/l": "nmol/L",
    "mol/l": "mol/L", "percent": "%", "pct": "%",
    "ml": "mL", "l": "L", "litre": "L", "litres": "L", "liter": "L", "liters": "L", "dl": "dL", "ul": "uL",
    "µl": "uL",
}

# mg/dL x factor = mmol/L, except where the SI unit named is umol/L.
# (factor, SI unit the factor leads to)
ANALYTES: dict[str, tuple[Decimal, str]] = {
    "glucose": (Decimal("0.0555"), "mmol/L"),
    "cholesterol": (Decimal("0.02586"), "mmol/L"),
    "triglycerides": (Decimal("0.01129"), "mmol/L"),
    "urea nitrogen": (Decimal("0.357"), "mmol/L"),
    "calcium": (Decimal("0.2495"), "mmol/L"),
    "magnesium": (Decimal("0.4114"), "mmol/L"),
    "phosphate": (Decimal("0.3229"), "mmol/L"),
    "uric acid": (Decimal("59.48"), "umol/L"),
    "creatinine": (Decimal("88.42"), "umol/L"),
    "bilirubin": (Decimal("17.1"), "umol/L"),
    "haemoglobin": (Decimal("0.6206"), "mmol/L"),   # from g/dL, see convert()
}
ANALYTE_ALIASES = {"glucose (fasting)": "glucose", "fasting plasma glucose": "glucose", "blood glucose": "glucose",
                   "total cholesterol": "cholesterol", "ldl cholesterol": "cholesterol",
                   "hdl cholesterol": "cholesterol", "triglyceride": "triglycerides", "bun": "urea nitrogen",
                   "serum creatinine": "creatinine", "total bilirubin": "bilirubin", "hemoglobin": "haemoglobin",
                   "hgb": "haemoglobin", "hb": "haemoglobin", "urate": "uric acid"}

_SPACES = re.compile(r"\s+")


def canonical(unit: str) -> str:
    """The canonical symbol for a unit as a person might type it."""
    if unit is None or not str(unit).strip():
        raise UnknownUnit("no unit given")
    raw = _SPACES.sub(" ", str(unit).strip())
    if raw in UNITS:
        return raw
    key = raw.lower().replace("μ", "µ")
    if key in ALIASES:
        return ALIASES[key]
    squeezed = key.replace(" ", "")
    if squeezed in ALIASES:
        return ALIASES[squeezed]
    for symbol in UNITS:
        if symbol.lower() == squeezed:
            return symbol
    raise UnknownUnit(f"unknown unit: {unit!r}")


def known(unit: str) -> bool:
    try:
        canonical(unit)
    except UnknownUnit:
        return False
    return True


def dimension(unit: str) -> str:
    return UNITS[canonical(unit)].dimension


def compatible(a: str, b: str, analyte: str | None = None) -> bool:
    """Whether a value in `a` can be expressed in `b`."""
    try:
        da, db = dimension(a), dimension(b)
    except UnknownUnit:
        return False
    if da == db:
        return True
    crosses = {da, db} == {"mass_concentration", "molar_concentration"}
    return crosses and analyte is not None and _analyte(analyte) is not None


def _analyte(name: str) -> str | None:
    key = _SPACES.sub(" ", name.strip().lower())
    key = ANALYTE_ALIASES.get(key, key)
    return key if key in ANALYTES else None


def _to_base(value: Decimal, unit: Unit) -> Decimal:
    return value * unit.to_base + unit.offset


def _from_base(value: Decimal, unit: Unit) -> Decimal:
    return (value - unit.offset) / unit.to_base


def _dec(value) -> Decimal:
    if isinstance(value, Decimal):
        return value
    if isinstance(value, bool):
        raise UnitError("a yes/no value is not a number")
    try:
        d = Decimal(str(value))
    except Exception as exc:
        raise UnitError(f"not a number: {value!r}") from exc
    if not d.is_finite():
        raise UnitError(f"not a finite number: {value!r}")
    return d


def convert_exact(value, from_unit: str, to_unit: str, analyte: str | None = None) -> Decimal:
    """`value` in `from_unit`, expressed in `to_unit`, unrounded."""
    v = _dec(value)
    src, dst = UNITS[canonical(from_unit)], UNITS[canonical(to_unit)]
    if src.dimension == dst.dimension:
        if src.symbol == dst.symbol:
            return v
        return _from_base(_to_base(v, src), dst)
    pair = {src.dimension, dst.dimension}
    if pair != {"mass_concentration", "molar_concentration"}:
        raise Incompatible(f"{src.symbol} measures {src.dimension.replace('_', ' ')}, "
                           f"{dst.symbol} measures {dst.dimension.replace('_', ' ')}")
    if analyte is None:
        raise AnalyteNeeded(f"converting {src.symbol} to {dst.symbol} depends on the substance; name the analyte")
    key = _analyte(analyte)
    if key is None:
        raise AnalyteNeeded(f"no conversion factor for analyte {analyte!r}")
    factor, si_symbol = ANALYTES[key]
    # The handbook factor runs from the conventional mass unit to the SI unit.
    conventional = UNITS["g/dL"] if key == "haemoglobin" else UNITS["mg/dL"]
    si = UNITS[si_symbol]
    if src.dimension == "mass_concentration":
        in_conventional = _from_base(_to_base(v, src), conventional)
        return _from_base(_to_base(in_conventional * factor, si), dst)
    in_si = _from_base(_to_base(v, src), si)
    return _from_base(_to_base(in_si / factor, conventional), dst)


def convert(value, from_unit: str, to_unit: str, analyte: str | None = None, places: int | None = 4) -> float:
    """As convert_exact, rounded half up to `places` decimal places (None for no rounding)."""
    exact = convert_exact(value, from_unit, to_unit, analyte)
    if places is None:
        return float(exact)
    return float(round_half_up(exact, places))


def round_half_up(x: Decimal, places: int = 0) -> Decimal:
    """Halves go towards positive infinity, as the forms round."""
    from decimal import ROUND_FLOOR
    q = Decimal(1).scaleb(-places)
    return ((x / q) + Decimal("0.5")).to_integral_value(rounding=ROUND_FLOOR) * q


# HbA1c has two reporting systems related by a line, not a factor.
def hba1c_ngsp_to_ifcc(percent) -> float:
    """NGSP percent to IFCC mmol/mol (the master equation)."""
    return float(round_half_up((_dec(percent) - Decimal("2.152")) / Decimal("0.09148"), 1))


def hba1c_ifcc_to_ngsp(mmol_per_mol) -> float:
    return float(round_half_up(Decimal("0.09148") * _dec(mmol_per_mol) + Decimal("2.152"), 2))


def convert_range(lo, hi, from_unit: str, to_unit: str, analyte: str | None = None,
                  places: int | None = 4) -> tuple[float | None, float | None]:
    """A validation range in another unit. Either bound may be None."""
    out_lo = None if lo is None else convert(lo, from_unit, to_unit, analyte, places)
    out_hi = None if hi is None else convert(hi, from_unit, to_unit, analyte, places)
    if out_lo is not None and out_hi is not None and out_lo > out_hi:
        out_lo, out_hi = out_hi, out_lo
    return out_lo, out_hi


def describe() -> list[dict]:
    """Every unit, its dimension and its aliases, for --list and for documentation."""
    by_symbol: dict[str, list[str]] = {s: [] for s in UNITS}
    for alias, symbol in ALIASES.items():
        by_symbol[symbol].append(alias)
    return [{"unit": s, "dimension": u.dimension, "aliases": sorted(by_symbol[s])} for s, u in UNITS.items()]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m ecrf.units", description="Convert a clinical measurement.")
    parser.add_argument("value", nargs="?")
    parser.add_argument("from_unit", nargs="?")
    parser.add_argument("to_unit", nargs="?")
    parser.add_argument("--analyte", help="needed between mass and molar concentration, e.g. glucose")
    parser.add_argument("--places", type=int, default=4)
    parser.add_argument("--list", action="store_true", help="list the known units")
    args = parser.parse_args(argv)
    if args.list:
        for row in describe():
            print(f"{row['unit']:<12} {row['dimension']:<20} {', '.join(row['aliases'])}")
        return 0
    if args.value is None or args.from_unit is None or args.to_unit is None:
        parser.print_usage(sys.stderr)
        return 2
    try:
        out = convert(args.value, args.from_unit, args.to_unit, args.analyte, args.places)
    except UnitError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(f"{args.value} {canonical(args.from_unit)} = {out:g} {canonical(args.to_unit)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
