"""Second opinions.

Every formula the application computes is written out again here, from the
published definition and with different machinery: Decimal arithmetic and
decimal rounding instead of floats and floor(x + 0.5). A test compares the
application with these. Nothing in this module imports from `ecrf`, for the
same reason backend/verification does not: a shared helper with a mistake
would agree with itself.

References
    BMI          weight (kg) / height (m) squared
    BSA          Mosteller: sqrt(height cm * weight kg / 3600)
    MAP          diastolic + (systolic - diastolic) / 3
    QTcF         Fridericia: QT / cube root of RR in seconds
    eGFR         CKD-EPI 2021 creatinine equation, without race
"""

import math
import statistics
from decimal import ROUND_HALF_UP, Decimal, getcontext

getcontext().prec = 40

LB_TO_KG = Decimal("0.45359237")
INCH_TO_CM = Decimal("2.54")
KPA_PER_MMHG = Decimal("0.133322")
UMOL_PER_MGDL = Decimal("88.42")


def D(x) -> Decimal:
    """Exact decimal from what a person typed: 70.1 means 70.1, not the
    nearest binary fraction."""
    return x if isinstance(x, Decimal) else Decimal(str(x))


def round_half_up(x, places: int = 0) -> Decimal:
    """Halves go towards positive infinity, the rule the forms use
    (24.5 -> 25, -2.5 -> -2). Decimal's ROUND_HALF_UP rounds halves away
    from zero, so negatives are mirrored through ROUND_HALF_DOWN."""
    q = Decimal(1).scaleb(-places)
    x = D(x)
    if x >= 0:
        return x.quantize(q, rounding=ROUND_HALF_UP)
    from decimal import ROUND_HALF_DOWN
    return x.quantize(q, rounding=ROUND_HALF_DOWN)


# ----------------------------------------------------------------- units

def to_kg(value, unit: str | None = None) -> Decimal:
    u = (unit or "kg").strip().lower()
    return D(value) * LB_TO_KG if u in ("lb", "lbs", "pound", "pounds") else D(value)


def to_cm(value, unit: str | None = None) -> Decimal:
    u = (unit or "cm").strip().lower()
    if u in ("m", "metre", "metres", "meter", "meters"):
        return D(value) * 100
    if u in ("in", "inch", "inches"):
        return D(value) * INCH_TO_CM
    return D(value)


def to_mmhg(value, unit: str | None = None) -> Decimal:
    u = (unit or "mmhg").replace(" ", "").lower()
    return D(value) / KPA_PER_MMHG if u == "kpa" else D(value)


def to_ms(value, unit: str | None = None) -> Decimal:
    u = (unit or "ms").strip().lower()
    return D(value) * 1000 if u in ("s", "sec", "second", "seconds") else D(value)


def to_mgdl(value, unit: str | None = None) -> Decimal:
    u = (unit or "mg/dl").strip().lower()
    return D(value) / UMOL_PER_MGDL if u in ("umol/l", "µmol/l", "micromol/l") else D(value)


# --------------------------------------------------------------- formulas

def bmi(weight, height, weight_unit: str | None = None, height_unit: str | None = None) -> Decimal | None:
    kg, cm = to_kg(weight, weight_unit), to_cm(height, height_unit)
    if kg <= 0 or cm <= 0:
        return None
    metres = cm / 100
    return round_half_up(kg / (metres * metres), 1)


def bsa(weight, height, weight_unit: str | None = None, height_unit: str | None = None) -> Decimal | None:
    kg, cm = to_kg(weight, weight_unit), to_cm(height, height_unit)
    if kg <= 0 or cm <= 0:
        return None
    return round_half_up((cm * kg / 3600).sqrt(), 2)


def mean_arterial_pressure(sbp, dbp, sbp_unit: str | None = None, dbp_unit: str | None = None) -> Decimal:
    s, d = to_mmhg(sbp, sbp_unit), to_mmhg(dbp, dbp_unit)
    return round_half_up(d + (s - d) / 3, 1)


def pulse_pressure(sbp, dbp, sbp_unit: str | None = None, dbp_unit: str | None = None) -> Decimal:
    return round_half_up(to_mmhg(sbp, sbp_unit) - to_mmhg(dbp, dbp_unit), 1)


def _cube_root(x: Decimal) -> Decimal:
    """Newton's method in Decimal, so the answer does not depend on the
    platform's cbrt."""
    if x == 0:
        return Decimal(0)
    guess = D(float(x) ** (1 / 3))
    for _ in range(60):
        nxt = (2 * guess + x / (guess * guess)) / 3
        if abs(nxt - guess) < Decimal("1e-30"):
            return nxt
        guess = nxt
    return guess


def qtcf(qt, rr=None, hr=None, qt_unit: str | None = None, rr_unit: str | None = None) -> Decimal | None:
    """Give RR (interval) or HR (beats per minute). RR wins when both are given."""
    qt_ms = to_ms(qt, qt_unit)
    if rr is not None:
        rr_s = to_ms(rr, rr_unit) / 1000
    elif hr is not None and D(hr) > 0:
        rr_s = Decimal(60) / D(hr)
    else:
        return None
    if rr_s <= 0:
        return None
    return round_half_up(qt_ms / _cube_root(rr_s), 0)


def egfr_ckd_epi_2021(creatinine, age: int, sex: str, unit: str | None = None) -> Decimal | None:
    """sex is "Female" or "Male"; anything else has no equation."""
    if sex not in ("Female", "Male"):
        return None
    scr = to_mgdl(creatinine, unit)
    if scr <= 0 or not 0 < age < 130:
        return None
    kappa, alpha = (Decimal("0.7"), -0.241) if sex == "Female" else (Decimal("0.9"), -0.302)
    ratio = float(scr / kappa)
    value = 142 * min(ratio, 1.0) ** alpha * max(ratio, 1.0) ** -1.2 * 0.9938 ** age
    if sex == "Female":
        value *= 1.012
    return round_half_up(repr(value), 0)


def age_at(year: int, birth_year: int) -> int:
    return year - birth_year


def derived(inputs: dict, birth_year: int | None = None, sex: str | None = None, year: int | None = None) -> dict:
    """Everything that follows from `inputs`, a map of quantity -> value or
    (value, unit). Returns quantity -> float, leaving out what cannot be
    computed. The same contract as ecrf.derive.compute, arrived at separately."""
    def get(key):
        v = inputs.get(key)
        if v is None:
            return None, None
        return v if isinstance(v, tuple) else (v, None)

    out: dict[str, float] = {}
    (w, wu), (h, hu) = get("weight"), get("height")
    if w is not None and h is not None:
        b = bmi(w, h, wu, hu)
        if b is not None:
            out["bmi"] = float(b)
            out["bsa"] = float(bsa(w, h, wu, hu))
    (s, su), (d, du) = get("sbp"), get("dbp")
    if s is not None and d is not None:
        out["map"] = float(mean_arterial_pressure(s, d, su, du))
        out["pulse_pressure"] = float(pulse_pressure(s, d, su, du))
    (qt, qtu), (rr, rru), (hr, _) = get("qt"), get("rr"), get("hr")
    if qt is not None and (rr is not None or hr is not None):
        q = qtcf(qt, rr, hr, qtu, rru)
        if q is not None:
            out["qtcf"] = float(q)
    (cr, cru) = get("creat")
    if cr is not None and birth_year and year and sex in ("Female", "Male"):
        e = egfr_ckd_epi_2021(cr, year - birth_year, sex, cru)
        if e is not None:
            out["egfr"] = float(e)
    (by, _), (cd, _) = get("birth_year"), get("consent_date")
    if by is not None and cd is not None:
        out["age_at_consent"] = float(cd - by)
    return out


# -------------------------------------------------------------- statistics

def mean(xs: list[float]) -> float:
    return math.fsum(xs) / len(xs)


def sample_sd(xs: list[float]) -> float:
    m = mean(xs)
    return math.sqrt(math.fsum((x - m) ** 2 for x in xs) / (len(xs) - 1))


def median(xs: list[float]) -> float:
    s = sorted(xs)
    n = len(s)
    return s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2


def quantile_linear(xs: list[float], q: float) -> float:
    """Linear interpolation between order statistics (numpy's default,
    R type 7)."""
    s = sorted(xs)
    pos = (len(s) - 1) * q
    lo = math.floor(pos)
    hi = min(lo + 1, len(s) - 1)
    return s[lo] + (s[hi] - s[lo]) * (pos - lo)


def summary(xs: list[float]) -> dict:
    return {"n": len(xs), "mean": mean(xs), "sd": sample_sd(xs) if len(xs) > 1 else None,
            "median": median(xs), "min": min(xs), "max": max(xs)}


def paired_t(before: list[float], after: list[float]) -> dict:
    """Paired t statistic and degrees of freedom for after - before."""
    diffs = [a - b for a, b in zip(after, before, strict=True)]
    n = len(diffs)
    m, sd = mean(diffs), sample_sd(diffs)
    se = sd / math.sqrt(n)
    return {"n": n, "mean_change": m, "sd": sd, "se": se, "t": m / se if se else math.inf, "df": n - 1}


def welch_t(a: list[float], b: list[float]) -> dict:
    va, vb = statistics.variance(a), statistics.variance(b)
    se = math.sqrt(va / len(a) + vb / len(b))
    df = (va / len(a) + vb / len(b)) ** 2 / (
        (va / len(a)) ** 2 / (len(a) - 1) + (vb / len(b)) ** 2 / (len(b) - 1))
    return {"t": (mean(a) - mean(b)) / se, "df": df, "se": se}


def percent(part: int, whole: int, places: int = 1) -> float:
    return 0.0 if not whole else float(round_half_up(Decimal(part) * 100 / Decimal(whole), places))


# ------------------------------------------------------------------ text

def levenshtein(a: str, b: str) -> int:
    """Plain dynamic programme; the reference for fuzzy-match tests."""
    if a == b:
        return 0
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def contains_verbatim(haystack: str, needle: str) -> bool:
    """Whitespace-insensitive, case-insensitive containment."""
    def squash(s):
        return " ".join(s.lower().split())
    return squash(needle) in squash(haystack)
