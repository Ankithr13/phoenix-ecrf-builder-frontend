"""Statistics in plain Python, from the textbook definitions.

No pandas, no scipy, nothing from `ecrf` or `verification`: a third
implementation, so that agreement between the application and its verifier
is not the only evidence. Student's t distribution is computed here from
the regularised incomplete beta function (continued fraction, Lentz's
method), which is the definition rather than a library call.
"""

import math
from datetime import date

Z_975 = 1.959963984540054   # the 97.5th percentile of the standard normal


def mean(xs):
    return math.fsum(xs) / len(xs)


def sd(xs):
    m = mean(xs)
    return math.sqrt(math.fsum((x - m) ** 2 for x in xs) / (len(xs) - 1))


def median(xs):
    s = sorted(xs)
    n = len(s)
    return s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2


def summary(xs):
    if not xs:
        return None
    return {"n": len(xs), "mean": mean(xs), "sd": sd(xs) if len(xs) > 1 else None, "median": median(xs),
            "min": min(xs), "max": max(xs)}


def _beta_cf(a, b, x):
    tiny = 1e-300
    c, d = 1.0, 1.0 - (a + b) * x / (a + 1)
    d = 1 / (d if abs(d) > tiny else tiny)
    h = d
    for m in range(1, 400):
        num = m * (b - m) * x / ((a + 2 * m - 1) * (a + 2 * m))
        d = 1 + num * d
        d = 1 / (d if abs(d) > tiny else tiny)
        c = 1 + num / c
        c = c if abs(c) > tiny else tiny
        h *= d * c
        num = -(a + m) * (a + b + m) * x / ((a + 2 * m) * (a + 2 * m + 1))
        d = 1 + num * d
        d = 1 / (d if abs(d) > tiny else tiny)
        c = 1 + num / c
        c = c if abs(c) > tiny else tiny
        delta = d * c
        h *= delta
        if abs(delta - 1) < 1e-16:
            break
    return h


def incomplete_beta(a, b, x):
    """Regularised I_x(a, b)."""
    if x <= 0:
        return 0.0
    if x >= 1:
        return 1.0
    front = math.exp(math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log(1 - x))
    if x < (a + 1) / (a + b + 2):
        return front * _beta_cf(a, b, x) / a
    return 1 - front * _beta_cf(b, a, 1 - x) / b


def t_two_sided_p(t, df):
    return incomplete_beta(df / 2, 0.5, df / (df + t * t))


def t_critical(df, confidence=0.95):
    """The t with two-sided tail probability 1 - confidence, by bisection."""
    lo, hi = 0.0, 1e6
    for _ in range(200):
        mid = (lo + hi) / 2
        if t_two_sided_p(mid, df) > 1 - confidence:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def subject_visit_means(rows, field):
    """(subject, visit) -> mean of that visit's repeats."""
    groups = {}
    for r in rows:
        if r["field_name"] == field and r["value_num"] is not None:
            groups.setdefault((r["subject_id"], r["visit"]), []).append(float(r["value_num"]))
    return {k: mean(v) for k, v in groups.items()}


def pairs(rows, field, baseline, analysis):
    m = subject_visit_means(rows, field)
    subjects = sorted({s for s, v in m if v == baseline} & {s for s, v in m if v == analysis})
    return [m[(s, baseline)] for s in subjects], [m[(s, analysis)] for s in subjects]


def descriptive(rows, field, baseline, analysis):
    m = subject_visit_means(rows, field)
    b = summary([x for (s, v), x in m.items() if v == baseline]) if baseline else None
    a = summary([x for (s, v), x in m.items() if v == analysis]) if analysis else None
    return None if b is None and a is None else {"baseline": b, "analysis": a}


def change_from_baseline(rows, field, baseline, analysis):
    base, end = pairs(rows, field, baseline, analysis)
    n = len(base)
    if n < 2:
        return None
    diffs = [e - b for b, e in zip(base, end, strict=True)]
    m, s = mean(diffs), sd(diffs)
    if s == 0:
        return {"n": n, "mean": m, "sd": 0.0, "ci_low": m, "ci_high": m, "t": None, "p": None}
    se = s / math.sqrt(n)
    half = t_critical(n - 1) * se
    return {"n": n, "mean": m, "sd": s, "ci_low": m - half, "ci_high": m + half, "t": m / se,
            "p": t_two_sided_p(m / se, n - 1)}


def responder_rate(rows, field, baseline, analysis, rule):
    base, end = pairs(rows, field, baseline, analysis)
    n = len(base)
    if n == 0:
        return None
    tested = [e - b for b, e in zip(base, end, strict=True)] if rule["on"] == "change" else end
    t = float(rule["value"])
    k = sum({"<": x < t, "<=": x <= t, ">": x > t, ">=": x >= t}[rule["op"]] for x in tested)
    p = k / n
    z2 = Z_975 ** 2
    centre = (p + z2 / (2 * n)) / (1 + z2 / n)
    half = Z_975 * math.sqrt(p * (1 - p) / n + z2 / (4 * n * n)) / (1 + z2 / n)
    return {"responders": k, "n": n, "rate": p, "ci_low": centre - half, "ci_high": centre + half}


def frequency(rows, field, visit, subjects):
    first = {}
    for r in sorted((r for r in rows if r["field_name"] == field and r["visit"] == visit and r["value_text"] is not None),
                    key=lambda r: r["repeat_num"]):
        first.setdefault(r["subject_id"], r["value_text"])
    n = len(first)
    if n == 0:
        return None
    counts = {}
    for v in first.values():
        counts[v] = counts.get(v, 0) + 1
    return {"n": n, "missing": max(subjects - n, 0),
            "categories": {k: {"count": c, "percent": 100.0 * c / n} for k, c in counts.items()}}


def percent_missing(rows, field, expected, subjects):
    total = subjects * sum(expected.values())
    if total == 0:
        return None
    present = {(r["subject_id"], r["visit"], r["repeat_num"]) for r in rows
               if r["field_name"] == field and r["visit"] in expected and r["repeat_num"] <= expected[r["visit"]]
               and (r["value_num"] is not None or r["value_text"] is not None)}
    return {"percent": 100.0 * (total - len(present)) / total, "expected": total, "present": len(present)}


def _day(text):
    try:
        return date.fromisoformat(str(text))
    except ValueError:
        return None


def teae_count(rows, field, visit_date_field, baseline):
    first, at_baseline = {}, {}
    for r in rows:
        if r["field_name"] != visit_date_field:
            continue
        d = _day(r["value_text"])
        if d is None:
            continue
        s = r["subject_id"]
        first[s] = min(first.get(s, d), d)
        if baseline and r["visit"] == baseline:
            at_baseline[s] = min(at_baseline.get(s, d), d)
    if not first:
        return None
    start = {**first, **at_baseline}
    emergent = set()
    for r in rows:
        if r["field_name"] == field:
            d = _day(r["value_text"])
            if d is not None and r["subject_id"] in start and d >= start[r["subject_id"]]:
                emergent.add(r["subject_id"])
    return {"subjects": len(emergent), "denominator": len(start), "percent": 100.0 * len(emergent) / len(start)}
