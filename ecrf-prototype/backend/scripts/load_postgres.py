"""Set up a Postgres database (Supabase, Neon, Railway) for a hosted deployment.

    python scripts/load_postgres.py [--env-file PATH] MODE [--replace]

Modes, one at a time:

    --migrate-only    apply the migrations and stop. For a real deployment.
    --admin EMAIL     apply the migrations and create the first administrator,
                      with the password in ADMIN_PASSWORD. They are asked to
                      choose their own at first sign-in. Never deletes anything.
    --accounts-only   the ten demo accounts, no patients. For a demo.
    (none)            the demo story: ten accounts and 16 synthetic patients
                      from scripts/demo_seed.py. For a demo.

The two demo modes need DEMO_PASSWORD set to a private password (not the
demo1234 written in this repository), because a hosted deployment is open
to anyone with the link. They refuse a database that already holds records,
unless --replace. With --replace the replacement is all or nothing: the demo
story is built and checked on a temporary SQLite file first, copied into a
scratch schema in the target and checked there, and only then swapped in, in
one transaction. If any step fails, the target keeps exactly what it had.

The target is DATABASE_URL. With --env-file, a database URL in that file
wins over any in the shell (DATABASE_PUBLIC_URL first, as Railway's
DATABASE_URL works only inside Railway). The script prints the host and
where the URL came from before it changes anything.
"""

import argparse
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
BACKEND = HERE.parent
DEFAULT_PASSWORD = "demo1234"   # written in the repository, so never for a hosted database
SCRATCH = "ecrf_load"           # the schema the demo story is checked in before the swap
URL_KEYS = ("DATABASE_PUBLIC_URL", "DATABASE_URL")


def _arguments(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--env-file", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--migrate-only", action="store_true")
    mode.add_argument("--admin", metavar="EMAIL")
    mode.add_argument("--accounts-only", action="store_true")
    parser.add_argument("--admin-name", default="Administrator")
    parser.add_argument("--replace", action="store_true")
    args = parser.parse_args(argv)
    if args.replace and (args.migrate_only or args.admin):
        parser.error("--replace goes with a demo mode only; --migrate-only and --admin never delete anything")
    return args


def database_url(file_values: dict | None, environ: dict) -> tuple[str | None, str]:
    """The target URL and where it came from. A URL in the --env-file is
    authoritative: a DATABASE_PUBLIC_URL left in the shell for another
    database must never override it. Only when the file names no database
    does the shell decide."""
    if file_values is not None:
        for key in URL_KEYS:
            if file_values.get(key):
                return file_values[key], f"{key} in the env file"
        for key in URL_KEYS:
            if environ.get(key):
                return environ[key], f"{key} in the shell (the env file names no database)"
        return None, "nowhere"
    if environ.get("DATABASE_URL"):
        return environ["DATABASE_URL"], "DATABASE_URL in the shell"
    return None, "nowhere"


def private_password(value: str | None, name: str) -> str:
    """A password fit for a database anyone with the link can reach."""
    value = (value or "").strip()
    if not value:
        raise SystemExit(f"Set {name} to a private password first. Nothing was changed.")
    if value == DEFAULT_PASSWORD:
        raise SystemExit(f"{name} is {DEFAULT_PASSWORD}, the password written in this repository. Choose a "
                         "private one. Nothing was changed.")
    if len(value) < 8:
        raise SystemExit(f"{name} must be at least 8 characters. Nothing was changed.")
    return value


ARGS = _arguments(sys.argv[1:]) if __name__ == "__main__" else None
SOURCE = "DATABASE_URL in the shell"
if ARGS:
    file_values = None
    if ARGS.env_file:
        from dotenv import dotenv_values, load_dotenv

        if not ARGS.env_file.exists():
            raise SystemExit(f"{ARGS.env_file} does not exist")
        file_values = dotenv_values(ARGS.env_file, interpolate=False)
        load_dotenv(ARGS.env_file, override=True, interpolate=False)
    url, SOURCE = database_url(file_values, dict(os.environ))
    if url is None:
        raise SystemExit("No database: set DATABASE_URL, or pass --env-file with one in it.")
    os.environ["DATABASE_URL"] = url
    # Checked before anything connects, so a refusal changes nothing.
    if ARGS.admin:
        private_password(os.getenv("ADMIN_PASSWORD"), "ADMIN_PASSWORD")
    elif not ARGS.migrate_only:
        private_password(os.getenv("DEMO_PASSWORD"), "DEMO_PASSWORD")
if "${{" in os.getenv("DATABASE_URL", ""):
    raise SystemExit("DATABASE_URL is a Railway reference, which only works inside Railway. Fill in "
                     "DATABASE_PUBLIC_URL from Railway > Postgres > Variables.")

sys.path.insert(0, str(BACKEND))

from sqlalchemy import Integer, create_engine, func, select  # noqa: E402

from ecrf.config import config  # noqa: E402
from ecrf.storage import db, migrate  # noqa: E402
from ecrf.storage.models import Base, Organisation, SapItem, User  # noqa: E402
from verification import expected_results as independent  # noqa: E402

# Sessions are signed with the build's SECRET_KEY and would never match the
# deployment's, so they are not copied. Everyone signs in afresh.
NOT_COPIED = {"session"}
# What the migrations insert by themselves (0005_identity): the sponsor
# organisation. A database holding only this is empty.
MIGRATION_ROWS = {"organisation": [("PHX",)]}


def _target() -> str:
    url = config.database_url
    if not url.startswith("postgresql"):
        raise SystemExit("DATABASE_URL must be a Postgres URL (postgresql://...). "
                         "For a local SQLite demo database use midterm-assets/demo/demo.sh.")
    if "[YOUR-PASSWORD]" in url:
        raise SystemExit("DATABASE_URL still says [YOUR-PASSWORD]. Put the Supabase database password there.")
    return url


def _host(url: str) -> str:
    """The host only, so the password in the URL is never printed."""
    return url.split("@", 1)[-1].split("/", 1)[0]


def existing_records(conn) -> dict[str, int]:
    """Rows the target holds beyond what the migrations insert. Empty means
    the database is new. A database upgraded from before accounts existed can
    hold protocols and no users, so every table is counted, not only users."""
    found = {}
    for table in Base.metadata.sorted_tables:
        n = conn.execute(select(func.count()).select_from(table)).scalar()
        if table.name == "organisation":
            expected = conn.execute(select(func.count()).select_from(table).where(
                table.c.code.in_([code for (code,) in MIGRATION_ROWS["organisation"]]))).scalar()
            n -= min(expected, 1)
        if n:
            found[table.name] = n
    return found


def _refuse_unless_empty(replace: bool) -> dict[str, int]:
    with db._engine.connect() as conn:
        found = existing_records(conn)
    if found and not replace:
        listed = ", ".join(f"{n} {t}" for t, n in sorted(found.items()))
        raise SystemExit(f"The target already holds records ({listed}). Nothing was changed. Run again with "
                         "--replace to swap them for the demo, or point DATABASE_URL at an empty database.")
    return found


def _clear(conn) -> None:
    for table in reversed(Base.metadata.sorted_tables):
        conn.execute(table.delete())


def _reset_sequences(conn) -> None:
    """Rows came in with their ids, so each id sequence must move past them."""
    for table in Base.metadata.sorted_tables:
        pk = list(table.primary_key.columns)
        if len(pk) == 1 and isinstance(pk[0].type, Integer):
            conn.exec_driver_sql(
                f"SELECT setval(pg_get_serial_sequence('\"{table.name}\"', '{pk[0].name}'), "
                f"COALESCE((SELECT MAX(\"{pk[0].name}\") FROM \"{table.name}\"), 0) + 1, false)")


# --------------------------------------------------------------- admin

def create_admin(email: str, name: str, password: str) -> None:
    """The first administrator of a real deployment, in the sponsor
    organisation the migrations created. Refuses if any account exists."""
    from ecrf.auth.passwords import hash_password

    email = email.strip().lower()
    if "@" not in email:
        raise SystemExit(f"{email!r} is not an email address. Nothing was changed.")
    with db.session() as s:
        users = s.scalar(select(func.count()).select_from(User))
        if users:
            raise SystemExit(f"The target already has {users} accounts. Sign in as an administrator and add "
                             "people under Admin > Users. Nothing was changed.")
        org = s.scalars(select(Organisation).where(Organisation.code == "PHX")).first()
        if org is None:
            raise SystemExit("The sponsor organisation the migrations create is missing. Nothing was changed.")
        s.add(User(email=email, name=name, org_id=org.id, role="admin", password_hash=hash_password(password),
                   must_change_password=True))
        s.commit()
    print(f"Administrator {email} created in {org.name}. They choose their own password at first sign-in.")


# ------------------------------------------------------------ demo modes

def load_accounts(replace: bool) -> None:
    """The ten demo accounts. Clearing and seeding are one transaction."""
    from ecrf.auth import demo

    _refuse_unless_empty(replace)
    with db.session() as s:
        _clear(s.connection())
        users = demo.seed(s, password=config.demo_password)
        s.commit()
    print(f"{len(users)} demo accounts created.")


def _build_story(workdir: Path) -> Path:
    """The demo story on a temporary SQLite file, in a separate process so it
    has its own engine and never sees the target's DATABASE_URL."""
    source = workdir / "demo.db"
    env = os.environ | {
        "DATABASE_URL": f"sqlite:///{source}",
        "ECRF_UPLOAD_DIR": str(workdir / "uploads"),
        "ECRF_BACKEND": "mock",
        "ECRF_ENV": "dev",
        "DEMO_PASSWORD": config.demo_password,
    }
    print("Building the demo story on a temporary SQLite database (about a minute)...")
    r = subprocess.run([sys.executable, str(HERE / "build_demo_db.py")], env=env, cwd=BACKEND,
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit(f"Building the demo story failed. Nothing in the target was changed.\n{r.stdout}{r.stderr}")
    return source


def _scratch_url(url: str) -> str:
    """The target, with the scratch schema searched first, for the verifier."""
    joiner = "&" if "?" in url else "?"
    return f"{url}{joiner}options=-csearch_path%3D{SCRATCH}"


def _copy_to_scratch(source: Path) -> dict[str, int]:
    """Every row of the local build into a scratch schema of the target. The
    tables the application uses are not touched."""
    counts = {}
    src = create_engine(f"sqlite:///{source}")
    with src.connect() as a, db._engine.begin() as b:
        b.exec_driver_sql(f'DROP SCHEMA IF EXISTS "{SCRATCH}" CASCADE')
        b.exec_driver_sql(f'CREATE SCHEMA "{SCRATCH}"')
        scratch = b.execution_options(schema_translate_map={None: SCRATCH})
        Base.metadata.create_all(scratch)
        for table in Base.metadata.sorted_tables:
            if table.name in NOT_COPIED:
                continue
            rows = [dict(r._mapping) for r in a.execute(select(table))]
            for i in range(0, len(rows), 500):
                scratch.execute(table.insert(), rows[i:i + 500])
            counts[table.name] = len(rows)
    src.dispose()
    return counts


def _results_match(source: Path, against: str, after_swap: bool = False) -> int:
    """The independent statistics agree between the local build and `against`."""
    src = create_engine(f"sqlite:///{source}")
    with src.connect() as conn:
        items = [(r.protocol_id, r.id, r.label) for r in conn.execute(select(SapItem.__table__))]
    src.dispose()
    for protocol_id, item_id, label in items:
        here = independent.item_results(f"sqlite:///{source}", protocol_id, item_id)
        there = independent.item_results(against, protocol_id, item_id)
        if here != there and after_swap:
            raise SystemExit(f"Results differ for {label!r} after the swap. The demo story is in place; "
                             "check it before using the deployment.")
        if here != there:
            raise SystemExit(f"Results differ after the copy for {label!r}. Nothing in the target was changed.")
    return len(items)


def _check_counts(conn, counts: dict[str, int], schema: str | None) -> None:
    prefix = f'"{schema}".' if schema else ""
    for name, n in counts.items():
        got = conn.exec_driver_sql(f'SELECT COUNT(*) FROM {prefix}"{name}"').scalar()
        if got != n:
            raise SystemExit(f"{name}: copied {n} rows but found {got}. Nothing in the target was changed.")


def _swap_in(counts: dict[str, int]) -> None:
    """One transaction: empty the application's tables, fill them from the
    checked scratch schema, check the counts. Any failure rolls all of it
    back, so the target keeps what it had."""
    with db._engine.begin() as conn:
        _clear(conn)
        for table in Base.metadata.sorted_tables:
            if table.name not in counts:
                continue
            cols = ", ".join(f'"{c.name}"' for c in table.columns)
            conn.exec_driver_sql(
                f'INSERT INTO "{table.name}" ({cols}) SELECT {cols} FROM "{SCRATCH}"."{table.name}"')
        _reset_sequences(conn)
        _check_counts(conn, counts, None)


def _drop_scratch() -> None:
    with db._engine.begin() as conn:
        conn.exec_driver_sql(f'DROP SCHEMA IF EXISTS "{SCRATCH}" CASCADE')


def load_story(replace: bool, url: str) -> None:
    replaced = _refuse_unless_empty(replace)
    with tempfile.TemporaryDirectory(prefix="ecrf-load-") as tmp:
        source = _build_story(Path(tmp))           # 1. built and checked locally
        try:
            counts = _copy_to_scratch(source)      # 2. copied beside the live tables
            with db._engine.connect() as conn:
                _check_counts(conn, counts, SCRATCH)
            checked = _results_match(source, _scratch_url(url))
            _swap_in(counts)                       # 3. swapped in, all or nothing
        finally:
            _drop_scratch()
        _results_match(source, url, after_swap=True)   # the live tables, to confirm
    if replaced:
        print("Replaced the records the target held.")
    print(f"Loaded {sum(counts.values())} rows into {len(counts)} tables; "
          f"{checked} results match the local build.")
    print("Demo accounts: the ten @phoenix.demo, @bgh.demo and @mrc.demo emails in docs/demo-data.md.")


def main() -> int:
    args = ARGS or _arguments([])
    url = _target()
    print(f"Target: {_host(url)} (from {SOURCE})")
    migrate.upgrade_head()
    print("Migrations applied.")
    if args.migrate_only:
        return 0
    if args.admin:
        create_admin(args.admin, args.admin_name, private_password(os.getenv("ADMIN_PASSWORD"), "ADMIN_PASSWORD"))
    elif args.accounts_only:
        load_accounts(args.replace)
    else:
        load_story(args.replace, url)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
