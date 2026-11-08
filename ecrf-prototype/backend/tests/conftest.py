"""Test setup shared by every test.

Every test uses the offline mock backend, so the suite needs no key and no
network. The database is a temporary SQLite file, unless DATABASE_URL already
points at Postgres:

    DATABASE_URL=postgresql://user:pass@host:5432/db pytest

Either way the schema is built by the real Alembic migrations, and every
table is emptied after each test.

The environment is set before anything from ecrf is imported, because
ecrf.config reads it once at import time and the engine is built from it.
The developer database, backend/ecrf.db, is never touched.
"""

import os
import tempfile

_TMP = tempfile.mkdtemp(prefix="ecrf-test-")
if not os.environ.get("DATABASE_URL", "").startswith(("postgres://", "postgresql")):
    os.environ["DATABASE_URL"] = f"sqlite:///{_TMP}/test.db"
os.environ["ECRF_BACKEND"] = "mock"
os.environ["ECRF_CONTEXT"] = "auto"
os.environ["ECRF_UPLOAD_DIR"] = f"{_TMP}/uploads"

import pytest  # noqa: E402
from sqlalchemy import text  # noqa: E402

from ecrf.storage import db, migrate  # noqa: E402
from ecrf.storage.models import Base  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def schema():
    migrate.upgrade_head()
    if not db.IS_SQLITE:
        # A shared Postgres may hold rows from an earlier run.
        with db.engine().begin() as c:
            # Quoted: "user" is a reserved word in Postgres.
            names = ", ".join(f'"{t.name}"' for t in reversed(Base.metadata.sorted_tables))
            c.execute(text(f"TRUNCATE {names} RESTART IDENTITY CASCADE"))


@pytest.fixture(autouse=True)
def clean_tables(schema):
    """Each test starts from empty tables but keeps the migrated schema."""
    yield
    with db.engine().begin() as conn:
        for table in reversed(Base.metadata.sorted_tables):
            conn.execute(table.delete())
