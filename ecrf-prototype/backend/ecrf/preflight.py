"""Checks to run before a deployment takes traffic.

A deploy that starts and then fails on the first request is worse than one
that refuses to start. This asks the questions that have each caused a bad
deploy on some project: is the database reachable and migrated, is the
secret the development default, would the session cookie travel over plain
http, is there a model key for the chosen backend, can uploads be written.

    python -m ecrf.preflight            # exit 0 when nothing fails
    python -m ecrf.preflight --json
    python -m ecrf.preflight --strict   # warnings fail too

It reads configuration and the database; it writes one temporary file to
the system temporary folder, where uploads are read, and removes it. No
route calls it.
"""

import argparse
import json
import sys
import tempfile
from dataclasses import asdict, dataclass
from pathlib import Path

PASS, WARN, FAIL = "pass", "warn", "fail"
MIN_SECRET_LENGTH = 32


@dataclass(frozen=True)
class Check:
    name: str
    status: str
    detail: str


def _get(cfg, name: str, default=None):
    return getattr(cfg, name, default)


def check_environment(cfg) -> Check:
    env = _get(cfg, "env", "dev")
    if env not in ("dev", "prod"):
        return Check("environment", FAIL, f"ECRF_ENV is {env!r}; it must be dev or prod")
    return Check("environment", PASS, f"running as {env}")


def check_secret(cfg, dev_default: str | None) -> Check:
    secret = _get(cfg, "secret_key", "") or ""
    prod = _get(cfg, "env", "dev") == "prod"
    if not secret:
        return Check("secret key", FAIL, "SECRET_KEY is empty; sessions cannot be signed")
    if dev_default and secret == dev_default:
        return Check("secret key", FAIL if prod else WARN,
                     "SECRET_KEY is the development default" + ("" if prod else "; fine on a laptop, never in production"))
    if len(secret) < MIN_SECRET_LENGTH:
        return Check("secret key", FAIL if prod else WARN,
                     f"SECRET_KEY has {len(secret)} characters; use at least {MIN_SECRET_LENGTH}")
    if len(set(secret)) < 8:
        return Check("secret key", WARN, "SECRET_KEY repeats a few characters; generate a random one")
    return Check("secret key", PASS, f"set, {len(secret)} characters")


def check_cookie(cfg) -> Check:
    prod = _get(cfg, "env", "dev") == "prod"
    if _get(cfg, "cookie_secure", False):
        return Check("session cookie", PASS, "sent over https only")
    return Check("session cookie", FAIL if prod else WARN, "the session cookie would be sent over plain http")


def check_sessions(cfg) -> Check:
    hours = _get(cfg, "session_hours", 12)
    if hours <= 0:
        return Check("session length", FAIL, f"SESSION_HOURS is {hours}; nobody could stay signed in")
    if hours > 24:
        return Check("session length", WARN, f"sessions last {hours} hours; a working day is usually enough")
    return Check("session length", PASS, f"{hours} hours")


def check_demo(cfg) -> Check:
    prod = _get(cfg, "env", "dev") == "prod"
    seeded = bool(_get(cfg, "seed_demo", False))
    if prod and seeded and _get(cfg, "demo_password", "") == "demo1234":
        return Check("demo accounts", FAIL, "production would seed demo accounts with the published password")
    if prod and seeded:
        return Check("demo accounts", WARN, "production seeds demo accounts")
    return Check("demo accounts", PASS, "seeded" if seeded else "not seeded")


def check_model(cfg) -> Check:
    backend = _get(cfg, "backend", "mock")
    if backend == "mock":
        prod = _get(cfg, "env", "dev") == "prod"
        return Check("model backend", WARN if prod else PASS,
                     "mock: only the bundled sample protocol can be extracted")
    key = _get(cfg, "llm_api_key", "") or ""
    base = _get(cfg, "llm_base_url", "") or ""
    if not key and "localhost" not in base and "127.0.0.1" not in base:
        return Check("model backend", FAIL, f"backend is {backend} but LLM_API_KEY is not set")
    if not _get(cfg, "llm_model", ""):
        return Check("model backend", FAIL, f"backend is {backend} but LLM_MODEL is not set")
    return Check("model backend", PASS, f"{backend}, model {_get(cfg, 'llm_model')}")


def check_threshold(cfg) -> Check:
    t = _get(cfg, "quote_match_threshold", 90)
    if not 0 <= t <= 100:
        return Check("quote threshold", FAIL, f"QUOTE_MATCH_THRESHOLD is {t}; it is a percentage")
    if t < 80:
        return Check("quote threshold", WARN, f"{t}: fabricated fields built from protocol vocabulary may pass")
    return Check("quote threshold", PASS, str(t))


def check_database_url(cfg) -> Check:
    url = _get(cfg, "database_url", "") or ""
    prod = _get(cfg, "env", "dev") == "prod"
    if not url:
        return Check("database url", FAIL, "DATABASE_URL is not set")
    if url.startswith("sqlite") and prod:
        return Check("database url", WARN, "production on SQLite: one file, one writer, lost with the container")
    kind = "sqlite" if url.startswith("sqlite") else "postgres" if url.startswith("postgresql") else url.split(":")[0]
    return Check("database url", PASS, kind)       # never the URL itself: it holds the password


def check_database(engine, schema_status) -> Check:
    """`schema_status(engine)` returns (applied revision, head revision)."""
    try:
        current, head = schema_status(engine)
    except Exception as exc:
        return Check("database", FAIL, f"cannot connect: {type(exc).__name__}")
    if current is None:
        return Check("database", FAIL, "no migrations have been applied; run alembic upgrade head")
    if current != head:
        return Check("database", FAIL, f"schema is at {current}, the code expects {head}; run alembic upgrade head")
    return Check("database", PASS, f"reachable, schema at {head}")


def check_uploads(folder: str | Path | None = None) -> Check:
    """An upload is copied to a temporary file, read, and deleted, so the
    system temporary folder (or `folder`) must be writable."""
    folder = Path(folder) if folder is not None else Path(tempfile.gettempdir())
    try:
        with tempfile.NamedTemporaryFile(dir=folder, prefix="preflight-", delete=True) as f:
            f.write(b"ok")
    except OSError as exc:
        return Check("upload folder", FAIL, f"cannot write to it: {type(exc).__name__}")
    return Check("upload folder", PASS, "writable")


def check_data_files(cfg) -> Check:
    folder = _get(cfg, "data_dir")
    library = Path(folder) / "cdash_library.yaml" if folder else None
    if library is None or not library.exists():
        return Check("CDASH library", FAIL, "data/cdash_library.yaml is missing; fields cannot be coded")
    return Check("CDASH library", PASS, "present")


def run(cfg, engine=None, schema_status=None, dev_default: str | None = None) -> list[Check]:
    checks = [check_environment(cfg), check_secret(cfg, dev_default), check_cookie(cfg), check_sessions(cfg),
              check_demo(cfg), check_model(cfg), check_threshold(cfg), check_database_url(cfg)]
    if engine is not None and schema_status is not None:
        checks.append(check_database(engine, schema_status))
    checks += [check_uploads(), check_data_files(cfg)]
    return checks


def verdict(checks: list[Check], strict: bool = False) -> int:
    """The exit code: 0 ready, 1 something fails (or warns, when strict)."""
    bad = {FAIL, WARN} if strict else {FAIL}
    return 1 if any(c.status in bad for c in checks) else 0


def render(checks: list[Check]) -> str:
    mark = {PASS: "ok  ", WARN: "warn", FAIL: "FAIL"}
    width = max(len(c.name) for c in checks)
    lines = [f"{mark[c.status]}  {c.name:<{width}}  {c.detail}" for c in checks]
    fails, warns = sum(c.status == FAIL for c in checks), sum(c.status == WARN for c in checks)
    lines.append(f"{len(checks)} checks: {fails} failed, {warns} warning(s)")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m ecrf.preflight", description="Is this deployment ready?")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--strict", action="store_true", help="treat warnings as failures")
    args = parser.parse_args(argv)
    from ecrf import config as config_module
    from ecrf.storage import db, migrate
    engine = getattr(db, "_engine", None) or db.engine()
    checks = run(config_module.config, engine, migrate.schema_status, getattr(config_module, "DEV_SECRET_KEY", None))
    if args.json:
        print(json.dumps({"ready": verdict(checks, args.strict) == 0, "checks": [asdict(c) for c in checks]}, indent=2))
    else:
        sys.stdout.write(render(checks))
    return verdict(checks, args.strict)


if __name__ == "__main__":
    raise SystemExit(main())
