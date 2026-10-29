"""Alembic environment. Uses the app's own config and models so the
migration target is always the same database the app talks to."""

from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine, pool, text

from ecrf.config import config as app_config
from ecrf.storage.models import Base

# Any fixed number; every process migrating this database uses the same one.
MIGRATION_LOCK_ID = 51920001

if context.config.config_file_name is not None:
    fileConfig(context.config.config_file_name)

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    context.configure(url=app_config.database_url, target_metadata=target_metadata,
                      literal_binds=True, compare_type=True)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    engine = create_engine(app_config.database_url, poolclass=pool.NullPool)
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
