"""Writes cases/preflight.jsonl: deployment settings and the verdict each
check must give.

    python tests/s14_resilience/make_cases.py

The expected verdicts are written here as a table of plain rules, one per
setting, read from the deployment notes rather than from ecrf.preflight.
"""

import itertools
import json
from pathlib import Path

CASES = Path(__file__).parent / "cases"
DEV_DEFAULT = "dev-secret-not-for-production"
SECRETS = {"empty": "", "dev_default": DEV_DEFAULT, "short": "abc123", "repetitive": "ab" * 20,
           "good": "k3Jx9mQ2vL7pR4tY8wZ1nB6cF5hD0sGa"}
ENVS = ["dev", "prod"]
COOKIES = [True, False]
HOURS = [0, 12, 72]
SEEDS = [(False, "demo1234"), (True, "demo1234"), (True, "a-private-demo-pass")]
BACKENDS = [("mock", "", ""), ("openai_compat", "", "gpt-x"), ("openai_compat", "sk-test", ""),
            ("openai_compat", "sk-test", "gpt-x")]
THRESHOLDS = [90, 70, 101]
URLS = ["", "sqlite:///./ecrf.db", "postgresql+psycopg://u:p@host/db"]


def expected(env, secret_name, cookie, hours, seed, backend, threshold, url) -> dict:
    prod = env == "prod"
    out = {"environment": "pass"}
    out["secret key"] = {"empty": "fail", "dev_default": "fail" if prod else "warn", "short": "fail" if prod else "warn",
                         "repetitive": "warn", "good": "pass"}[secret_name]
    out["session cookie"] = "pass" if cookie else ("fail" if prod else "warn")
    out["session length"] = "fail" if hours <= 0 else "warn" if hours > 24 else "pass"
    seeded, password = seed
    out["demo accounts"] = "pass" if not (prod and seeded) else "fail" if password == "demo1234" else "warn"
    name, key, model = backend
    if name == "mock":
        out["model backend"] = "warn" if prod else "pass"
    else:
        out["model backend"] = "pass" if key and model else "fail"
    out["quote threshold"] = "fail" if not 0 <= threshold <= 100 else "warn" if threshold < 80 else "pass"
    out["database url"] = "fail" if not url else "warn" if prod and url.startswith("sqlite") else "pass"
    return out


def preflight_cases() -> list[dict]:
    rows = []
    # Every pair of settings appears; the full product would be 12,960 rows.
    axes = [ENVS, list(SECRETS), COOKIES, HOURS, SEEDS, BACKENDS, THRESHOLDS, URLS]
    base = ["dev", "good", True, 12, SEEDS[0], BACKENDS[0], 90, URLS[1]]
    seen = set()
    for i, j in itertools.combinations(range(len(axes)), 2):
        for a, b in itertools.product(axes[i], axes[j]):
            combo = list(base)
            combo[i], combo[j] = a, b
            key = json.dumps(combo)
            if key in seen:
                continue
            seen.add(key)
            env, secret_name, cookie, hours, seed, backend, threshold, url = combo
            rows.append({"env": env, "secret": secret_name, "cookie_secure": cookie, "session_hours": hours,
                         "seed_demo": seed[0], "demo_password": seed[1], "backend": backend[0], "llm_api_key": backend[1],
                         "llm_model": backend[2], "quote_match_threshold": threshold, "database_url": url,
                         "expected": expected(*combo)})
    for combo in itertools.product(["prod"], list(SECRETS), COOKIES, [12], SEEDS, BACKENDS, [90], URLS):
        key = json.dumps(list(combo))
        if key in seen:
            continue
        seen.add(key)
        env, secret_name, cookie, hours, seed, backend, threshold, url = combo
        rows.append({"env": env, "secret": secret_name, "cookie_secure": cookie, "session_hours": hours,
                     "seed_demo": seed[0], "demo_password": seed[1], "backend": backend[0], "llm_api_key": backend[1],
                     "llm_model": backend[2], "quote_match_threshold": threshold, "database_url": url,
                     "expected": expected(*combo)})
    return rows


TABLES = {"preflight.jsonl": preflight_cases}


def main() -> None:
    CASES.mkdir(exist_ok=True)
    for name, make in TABLES.items():
        rows = make()
        with open(CASES / name, "w", encoding="utf-8", newline="\n") as f:
            for row in rows:
                f.write(json.dumps(row, sort_keys=True) + "\n")
        print(f"{name}: {len(rows)} cases")


if __name__ == "__main__":
    main()
