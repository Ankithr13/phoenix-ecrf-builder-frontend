"""scripts/load_postgres.py: where it points, what it refuses, and that a
replacement is all or nothing.

The refusals are checked without a database. The all-or-nothing replacement
needs PostgreSQL (it swaps a scratch schema in one transaction); those tests
run when ECRF_TEST_POSTGRES_URL points at an empty database you can write to,
for example postgresql://user:pass@localhost:5432/scratch, and are skipped
otherwise."""

import importlib.util
import os
import subprocess
import sys
from pathlib import Path

import pytest
from sqlalchemy import create_engine, insert

from ecrf.storage.models import Base, Organisation

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "load_postgres.py"
UNREACHABLE = "postgresql://nobody:secret@127.0.0.1:1/none"


def _module():
    spec = importlib.util.spec_from_file_location("load_postgres", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _run(*args, env=None, drop=("DATABASE_URL", "DATABASE_PUBLIC_URL", "DEMO_PASSWORD", "ADMIN_PASSWORD")):
    base = {k: v for k, v in os.environ.items() if k not in drop}
    return subprocess.run([sys.executable, str(SCRIPT), *args], env={**base, **(env or {})},
                          capture_output=True, text=True, timeout=60)


# ------------------------------------------------------------ which database

def test_a_railway_reference_is_refused_before_anything_connects():
    r = _run("--migrate-only", env={"DATABASE_URL": "${{Postgres.DATABASE_URL}}"})
    assert r.returncode != 0
    assert "Railway reference" in r.stderr + r.stdout


@pytest.mark.parametrize("file_values,environ,expected", [
    # The file names a database: it wins over anything in the shell.
    ({"DATABASE_URL": "postgresql://staging"}, {"DATABASE_PUBLIC_URL": "postgresql://prod"}, "postgresql://staging"),
    ({"DATABASE_URL": "postgresql://staging"}, {"DATABASE_URL": "postgresql://prod"}, "postgresql://staging"),
    ({"DATABASE_PUBLIC_URL": "postgresql://staging-public", "DATABASE_URL": "postgresql://staging-internal"},
     {"DATABASE_PUBLIC_URL": "postgresql://prod"}, "postgresql://staging-public"),
    # The file names none: the shell decides, public URL first.
    ({"DEMO_PASSWORD": "x"}, {"DATABASE_PUBLIC_URL": "postgresql://a", "DATABASE_URL": "postgresql://b"},
     "postgresql://a"),
    ({}, {"DATABASE_URL": "postgresql://b"}, "postgresql://b"),
    ({"DATABASE_URL": ""}, {"DATABASE_URL": "postgresql://b"}, "postgresql://b"),
    # No file: only DATABASE_URL, as before.
    (None, {"DATABASE_URL": "postgresql://b", "DATABASE_PUBLIC_URL": "postgresql://a"}, "postgresql://b"),
    (None, {"DATABASE_PUBLIC_URL": "postgresql://a"}, None),
    ({}, {}, None),
])
def test_which_database(file_values, environ, expected):
    url, source = _module().database_url(file_values, environ)
    assert url == expected
    if file_values and any(file_values.get(k) for k in ("DATABASE_URL", "DATABASE_PUBLIC_URL")):
        assert "env file" in source


def test_a_database_url_in_the_env_file_beats_a_public_url_in_the_shell(tmp_path):
    """The case from review: --env-file staging.env while the shell still holds
    production's DATABASE_PUBLIC_URL. The file's (here deliberately unusable)
    URL must be the one used, so the script stops before connecting anywhere."""
    env_file = tmp_path / "staging.env"
    env_file.write_text("DATABASE_URL=${{Postgres.DATABASE_URL}}\n")
    r = _run("--env-file", str(env_file), "--migrate-only", env={"DATABASE_PUBLIC_URL": UNREACHABLE})
    assert r.returncode != 0
    assert "Railway reference" in r.stderr + r.stdout, "the shell's production URL was used"


def test_without_a_database_url_anywhere_nothing_happens(tmp_path):
    env_file = tmp_path / "empty.env"
    env_file.write_text("DEMO_PASSWORD=a-private-pass\n")
    r = _run("--env-file", str(env_file), "--migrate-only")
    assert r.returncode != 0 and "No database" in r.stderr + r.stdout


# ------------------------------------------------------------ passwords

@pytest.mark.parametrize("value", [None, "", "   ", "demo1234", " demo1234 ", "short"])
def test_a_public_or_empty_password_is_refused(value):
    with pytest.raises(SystemExit, match="Nothing was changed"):
        _module().private_password(value, "DEMO_PASSWORD")


def test_a_private_password_is_accepted():
    assert _module().private_password("  a-private-pass ", "DEMO_PASSWORD") == "a-private-pass"


@pytest.mark.parametrize("args", [(), ("--accounts-only",), ("--replace",), ("--accounts-only", "--replace")])
@pytest.mark.parametrize("password", [None, "demo1234"])
def test_demo_modes_refuse_the_repository_password_before_connecting(args, password):
    env = {"DATABASE_URL": UNREACHABLE}
    if password is not None:
        env["DEMO_PASSWORD"] = password
    r = _run(*args, env=env)
    out = r.stderr + r.stdout
    assert r.returncode != 0 and "DEMO_PASSWORD" in out and "Nothing was changed" in out
    assert "Target:" not in out, "it must stop before touching the database"


def test_the_first_administrator_needs_a_private_password_before_connecting():
    r = _run("--admin", "owner@example.org", env={"DATABASE_URL": UNREACHABLE, "ADMIN_PASSWORD": "demo1234"})
    assert r.returncode != 0 and "ADMIN_PASSWORD" in r.stderr + r.stdout


def test_migrate_only_needs_no_password():
    r = _run("--migrate-only", env={"DATABASE_URL": UNREACHABLE})
    out = r.stderr + r.stdout
    assert "DEMO_PASSWORD" not in out and "Target: 127.0.0.1:1" in out


@pytest.mark.parametrize("args", [("--migrate-only", "--replace"), ("--admin", "a@b.org", "--replace"),
                                  ("--admin", "a@b.org", "--accounts-only")])
def test_options_that_do_not_go_together(args):
    r = _run(*args, env={"DATABASE_URL": UNREACHABLE})
    assert r.returncode == 2


# ------------------------------------------------------------ what counts as empty

@pytest.fixture
def scratch_db(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'target.db'}")
    Base.metadata.create_all(engine)
    with engine.begin() as conn:     # what migration 0005 inserts
        conn.execute(insert(Organisation.__table__).values(name="Phoenix Clinical Demo", type="sponsor", code="PHX"))
    yield engine
    engine.dispose()


def test_a_newly_migrated_database_is_empty(scratch_db):
    with scratch_db.connect() as conn:
        assert _module().existing_records(conn) == {}


def test_protocols_without_any_accounts_are_existing_records(scratch_db):
    """A database upgraded from before accounts existed: protocols, no users.
    It must not pass for empty."""
    with scratch_db.begin() as conn:
        conn.execute(insert(Base.metadata.tables["protocol"]).values(
            org_id=1, name="Old study", filename="old.pdf", text_hash="0" * 64, normalised="text", pages=1,
            tokens_estimate=1, uploaded_by="someone", sections=[]))
    with scratch_db.connect() as conn:
        assert _module().existing_records(conn) == {"protocol": 1}


def test_an_extra_organisation_is_an_existing_record(scratch_db):
    with scratch_db.begin() as conn:
        conn.execute(insert(Organisation.__table__).values(name="Boston General Demo", type="site", code="BGH"))
    with scratch_db.connect() as conn:
        assert _module().existing_records(conn) == {"organisation": 1}


# ------------------------------------------------------------ against PostgreSQL

PG = os.getenv("ECRF_TEST_POSTGRES_URL")
needs_postgres = pytest.mark.skipif(not PG, reason="set ECRF_TEST_POSTGRES_URL to an empty Postgres database")

DRIVER = r'''
import importlib.util, sys
from sqlalchemy import text
spec = importlib.util.spec_from_file_location("load_postgres", sys.argv[1])
lp = importlib.util.module_from_spec(spec); spec.loader.exec_module(lp)
lp.migrate.upgrade_head()
step = sys.argv[2]

def subjects():
    with lp.db._engine.connect() as c:
        return c.execute(text("SELECT COUNT(*) FROM subject")).scalar()

def scratch_left():
    with lp.db._engine.connect() as c:
        return c.execute(text("SELECT COUNT(*) FROM information_schema.schemata WHERE schema_name = 'ecrf_load'")).scalar()

if step == "reset":
    with lp.db._engine.begin() as c:
        lp._clear(c)
        c.execute(text("INSERT INTO organisation (name, type, code, created_at) VALUES ('Phoenix Clinical Demo', 'sponsor', 'PHX', CURRENT_TIMESTAMP)"))
elif step == "load":
    lp.load_story(True, lp.config.database_url)
elif step.startswith("fail-"):
    real = lp._check_counts
    def broken(conn, counts, schema):
        if (step == "fail-in-swap" and schema is None) or (step == "fail-in-scratch" and schema):
            raise SystemExit("injected failure")
        return real(conn, counts, schema)
    lp._check_counts = broken
    try:
        lp.load_story(True, lp.config.database_url)
    except SystemExit:
        pass
    else:
        raise AssertionError("the injected failure did not stop the load")
print(f"subjects={subjects()} scratch={scratch_left()}")
'''


def _drive(step: str, tmp_path) -> str:
    env = {k: v for k, v in os.environ.items() if k not in ("DATABASE_PUBLIC_URL",)}
    env.update(DATABASE_URL=PG, DEMO_PASSWORD="a-private-pass", ECRF_UPLOAD_DIR=str(tmp_path / "uploads"))
    r = subprocess.run([sys.executable, "-c", DRIVER, str(SCRIPT), step], env=env, capture_output=True, text=True,
                       timeout=600, cwd=SCRIPT.parent.parent)
    assert r.returncode == 0, r.stdout + r.stderr
    return r.stdout.strip().splitlines()[-1]


@needs_postgres
def test_a_failed_replacement_leaves_the_existing_data(tmp_path):
    _drive("reset", tmp_path)
    loaded = _drive("load", tmp_path)
    assert loaded.startswith("subjects=") and loaded != "subjects=0 scratch=0" and loaded.endswith("scratch=0")
    # A failure while the copy is being checked, and one inside the swap itself.
    assert _drive("fail-in-scratch", tmp_path) == loaded
    assert _drive("fail-in-swap", tmp_path) == loaded
