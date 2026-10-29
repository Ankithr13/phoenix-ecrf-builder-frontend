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
    er.subjects_per_visit(config.database_url, 1)
    assert er._ENGINES[config.database_url].pool._pre_ping
