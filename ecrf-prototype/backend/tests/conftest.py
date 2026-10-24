"""Test setup shared by every test.

Default: the offline mock backend and a local SQLite file, so the suite
needs no key, no network and no database server.

To run the same suite against Postgres, set DATABASE_URL first:
    DATABASE_URL=postgresql://user:pass@host:5432/db pytest
The schema is then built with the real Alembic migrations, and the tables
are emptied first so results do not depend on earlier runs.
"""

import os
from pathlib import Path

import pytest

os.environ.setdefault("ECRF_BACKEND", "mock")

BACKEND = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="session", autouse=True)
def _database():
    from sqlalchemy import text

    from ecrf.storage import db

    if db.IS_SQLITE:
        db.init_db()
        yield
        return

    from alembic import command
    from alembic.config import Config

    cfg = Config(str(BACKEND / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND / "migrations"))
    command.upgrade(cfg, "head")
    with db.engine().begin() as c:
        names = ", ".join(t.name for t in reversed(db.Base.metadata.sorted_tables))
        c.execute(text(f"TRUNCATE {names} RESTART IDENTITY CASCADE"))
    yield
