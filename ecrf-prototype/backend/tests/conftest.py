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
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402

from ecrf.api.app import app  # noqa: E402
from ecrf.auth import demo, sessions  # noqa: E402
from ecrf.storage import db, migrate  # noqa: E402
from ecrf.storage.models import Base  # noqa: E402

PASSWORD = "demo1234"
# One account per role, named for what each does in a test.
ADMIN, BUILDER, APPROVER, MONITOR, AUDITOR = (
    "admin@phoenix.demo", "builder@phoenix.demo", "dm@phoenix.demo", "cra@phoenix.demo", "auditor@phoenix.demo")
PI, BGH, ENTRY, MRC = "pi@bgh.demo", "crc@bgh.demo", "entry@bgh.demo", "crc@mrc.demo"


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
    sessions._failures.clear()


@pytest.fixture
def demo_accounts():
    with db.session() as s:
        demo.seed(s, PASSWORD)
    return {"builder": BUILDER, "approver": APPROVER, "bgh": BGH, "mrc": MRC}


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


def fresh_client() -> TestClient:
    """A second browser, for tests that need two users at once."""
    return TestClient(app)


def login(c: TestClient, email: str, password: str = PASSWORD) -> dict:
    r = c.post("/api/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return r.json()
