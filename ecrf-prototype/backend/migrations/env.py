"""Alembic environment. Uses the app's own config and models so the
migration target is always the same database the app talks to. SQLite
cannot ALTER most things in place, so batch mode is on there: Alembic
rebuilds the table behind the scenes when a migration changes a column."""

from logging.config import fileConfig

from alembic import context
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, inspect, pool, text

from ecrf.config import config as app_config
from ecrf.storage.models import Base

# Any fixed number; every process migrating this database uses the same one.
MIGRATION_LOCK_ID = 51920001

# The app and the tests also run migrations in-process (ecrf.storage.migrate),
# so the loggers they already set up must survive alembic.ini's logging setup.
if context.config.config_file_name is not None:
    fileConfig(context.config.config_file_name, disable_existing_loggers=False)

target_metadata = Base.metadata


def _url() -> str:
    """The app's DATABASE_URL, unless a caller named another database in
    the Alembic config (scripts and tests that migrate a separate file)."""
    return context.config.get_main_option("sqlalchemy.url") or app_config.database_url


def run_migrations_offline() -> None:
    context.configure(url=_url(), target_metadata=target_metadata,
                      literal_binds=True, compare_type=True)
    with context.begin_transaction():
        context.run_migrations()


def _adopt_unversioned(connection) -> None:
    """A database built by the old create_all() path (local SQLite before
    migrations owned the schema everywhere) has tables but no alembic_version.
    Record the revision its tables already match, so upgrading adds only what
    is missing instead of failing on "table already exists"."""
    insp = inspect(connection)
    if insp.has_table("alembic_version") or not insp.has_table("protocol"):
        return
    rev = "0001"
    if insp.has_table("extraction_job"):
        cols = {c["name"] for c in insp.get_columns("extraction_job")}
        rev = "0004" if "heartbeat_at" in cols else "0003" if "refresh" in cols else "0002"
    MigrationContext.configure(connection).stamp(ScriptDirectory.from_config(context.config), rev)


def run_migrations_online() -> None:
    engine = create_engine(_url(), poolclass=pool.NullPool)
    with engine.begin() as connection:  # committed on its own, before the upgrade
        _adopt_unversioned(connection)
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata,
                          compare_type=True, render_as_batch=connection.dialect.name == "sqlite")
        with context.begin_transaction():
            if connection.dialect.name == "postgresql":
                # Several API replicas start at once on a deploy and each runs
                # "alembic upgrade head". The lock makes them take turns; the
                # later ones then find nothing left to do. Released on commit.
                connection.execute(text("SELECT pg_advisory_xact_lock(:id)"),
                                   {"id": MIGRATION_LOCK_ID})
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
