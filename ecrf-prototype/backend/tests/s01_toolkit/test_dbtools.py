"""Database helpers used by assertions."""

import pytest
from ecrf_testkit import accounts, dbtools
from ecrf_testkit.plugin import assert_unchanged

from ecrf.storage import models

pytestmark = pytest.mark.api


def test_table_names_match_the_models(empty_world):
    assert set(dbtools.table_names()) == set(models.Base.metadata.tables) | {"alembic_version"}


def test_counts(empty_world):
    assert dbtools.count(models.User) == len(accounts.ACCOUNTS)
    assert dbtools.table_counts()["organisation"] == 3
    assert set(dbtools.org_ids()) == {"PHX", "BGH", "MRC"}
    assert dbtools.org_id("BGH") == dbtools.org_ids()["BGH"]
    assert isinstance(dbtools.user_id("admin@phoenix.demo"), int)


def test_changed_tables():
    before = {"a": 1, "b": 2, "session": 0}
    after = {"a": 1, "b": 5, "session": 3}
    assert dbtools.changed_tables(before, after) == {"b": (2, 5), "session": (0, 3)}
    assert dbtools.changed_tables(before, after, ignore=("session",)) == {"b": (2, 5)}


def test_assert_unchanged_passes_and_fails(empty_world):
    before = dbtools.table_counts()
    empty_world.as_("admin").get("/api/auth/me")
    assert_unchanged(before)
    doctored = dict(before, user=before["user"] - 1)
    with pytest.raises(AssertionError, match="user"):
        assert_unchanged(doctored)


def test_schema_readers(empty_world):
    assert "email" in dbtools.columns("user")
    assert dbtools.alembic_revision() == dbtools.head_revision()
    assert any("organisation" in str(fk) for fk in dbtools.foreign_keys("user"))
    assert isinstance(dbtools.indexes("observation"), list)
    assert isinstance(dbtools.unique_constraints("subject"), list)
