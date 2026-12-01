"""Database settings and migrations."""

from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext

from ecrf.config import config, normalise_database_url
from ecrf.storage import db
from ecrf.storage.models import Base


def test_railway_style_urls_get_the_psycopg_driver():
    assert normalise_database_url("postgres://u:p@h:5432/d") == "postgresql+psycopg://u:p@h:5432/d"
    assert normalise_database_url("postgresql://u:p@h/d") == "postgresql+psycopg://u:p@h/d"
    assert normalise_database_url("postgresql+psycopg://u@h/d") == "postgresql+psycopg://u@h/d"
    assert normalise_database_url("sqlite:///x.db") == "sqlite:///x.db"


def test_database_schema_matches_the_models():
    """On Postgres the schema comes from the migrations, so this fails if
    someone changes a model without adding a migration."""
    with db.engine().connect() as conn:
        diff = compare_metadata(MigrationContext.configure(conn), Base.metadata)
    assert diff == []


def test_database_is_reachable():
    assert db.ping()


def test_verification_engine_checks_connections_before_use():
    # After a Postgres restart the dashboard's independent check must not
    # reuse a dead pooled connection.
    from verification import expected_results as er
    er.item_results(config.database_url, 1, 1)  # no such row: {} after connecting
    assert er._ENGINES[config.database_url].pool._pre_ping


def test_a_database_without_migration_history_is_adopted(tmp_path):
    """Local SQLite files made by the old create_all() path have tables but no
    alembic_version. Upgrading one must keep its rows and add only what is
    missing, from either shape such a file can have."""
    import os
    import subprocess
    import sys
    from pathlib import Path

    from alembic.config import Config
    from alembic.script import ScriptDirectory
    from sqlalchemy import create_engine, text

    backend = Path(__file__).resolve().parents[1]
    head = ScriptDirectory.from_config(Config(str(backend / "alembic.ini"))).get_current_head()
    path = tmp_path / "old.db"
    url = f"sqlite:///{path}"
    env = {**os.environ, "DATABASE_URL": url}

    def alembic(*args):
        return subprocess.run([sys.executable, "-m", "alembic", *args], cwd=backend, env=env,
                              capture_output=True, text=True)

    for shape in ("0001", "0004"):          # before and after the job queue
        path.unlink(missing_ok=True)
        assert alembic("upgrade", shape).returncode == 0
        eng = create_engine(url)
        with eng.begin() as c:
            c.execute(text("INSERT INTO protocol (name, filename, text_hash, normalised, sections, pages, "
                           "tokens_estimate, uploaded_by, uploaded_at) VALUES ('p', 'p.pdf', 'h', 't', '[]', "
                           "1, 1, 'someone', '2026-10-20 00:00:00')"))
            c.execute(text("DROP TABLE alembic_version"))
        r = alembic("upgrade", "head")
        assert r.returncode == 0, r.stderr[-600:]
        with eng.connect() as c:
            assert c.execute(text("SELECT count(*) FROM protocol")).scalar() == 1
            assert c.execute(text("SELECT version_num FROM alembic_version")).scalar() == head
        eng.dispose()
