"""Each migration, applied and undone on its own."""

import re
from itertools import pairwise

import pytest
from sqlalchemy import inspect

from ecrf.storage import migrate, models

from . import scratch

pytestmark = [pytest.mark.migration, pytest.mark.slow]

REVISIONS = scratch.revisions()
IDS = [r.revision for r in REVISIONS]


def test_there_is_one_unbroken_line_of_migrations():
    assert REVISIONS[0].down_revision is None
    for older, newer in pairwise(REVISIONS):
        assert newer.down_revision == older.revision, f"{newer.revision} does not follow {older.revision}"
    from alembic.script import ScriptDirectory
    script = ScriptDirectory.from_config(migrate.alembic_config())
    assert len(script.get_heads()) == 1, "two migrations claim to be the latest"


@pytest.mark.parametrize("rev", REVISIONS, ids=IDS)
def test_migration_file_conventions(rev):
    assert re.fullmatch(r"\d{4}[a-z]?", rev.revision), "revision ids are four digits"
    name = rev.path.replace("\\", "/").rsplit("/", 1)[-1]
    assert name.startswith(rev.revision + "_") and name.endswith(".py")
    assert rev.doc and len(rev.doc.strip()) > 10, "a migration says what it does"
    source = open(rev.path, encoding="utf-8").read()
    assert "def upgrade()" in source and "def downgrade()" in source


def test_upgrading_an_empty_database_reaches_head():
    with scratch.database() as (cfg, engine):
        assert scratch.current(engine) is None
        scratch.upgrade(cfg)
        assert scratch.current(engine) == IDS[-1]
        assert set(inspect(engine).get_table_names()) - {"alembic_version"} == set(models.Base.metadata.tables)


def test_upgrading_twice_changes_nothing():
    with scratch.database() as (cfg, engine):
        scratch.upgrade(cfg)
        before = scratch.describe(engine)
        scratch.upgrade(cfg)
        assert scratch.describe(engine) == before


@pytest.fixture(scope="module")
def stepped():
    """Upgrade one revision at a time, recording the schema after each."""
    with scratch.database() as (cfg, engine):
        seen = {}
        for rev in IDS:
            scratch.upgrade(cfg, rev)
            seen[rev] = (scratch.current(engine), scratch.describe(engine))
        yield cfg, engine, seen


@pytest.mark.parametrize("rev", IDS)
def test_each_step_up_lands_on_its_revision(stepped, rev):
    _, _, seen = stepped
    assert seen[rev][0] == rev


@pytest.mark.parametrize("index", range(1, len(IDS)), ids=IDS[1:])
def test_no_step_drops_a_table_or_a_column_that_holds_data(stepped, index):
    """Later migrations may add, and may reshape, but a table that existed
    keeps existing: nothing a deployed database holds is thrown away."""
    _, _, seen = stepped
    before, after = seen[IDS[index - 1]][1], seen[IDS[index]][1]
    assert set(before) <= set(after), f"{IDS[index]} drops {sorted(set(before) - set(after))}"


def test_stepwise_and_direct_upgrades_agree(stepped):
    _, _, seen = stepped
    with scratch.database() as (cfg, engine):
        scratch.upgrade(cfg)
        assert scratch.describe(engine) == seen[IDS[-1]][1]


@pytest.mark.parametrize("index", range(len(IDS) - 1, 0, -1), ids=[IDS[i] for i in range(len(IDS) - 1, 0, -1)])
def test_each_step_down_restores_the_schema_before_it(index):
    with scratch.database() as (cfg, engine):
        scratch.upgrade(cfg, IDS[index - 1])
        before = scratch.describe(engine)
        scratch.upgrade(cfg, IDS[index])
        scratch.downgrade(cfg, IDS[index - 1])
        assert scratch.current(engine) == IDS[index - 1]
        after = scratch.describe(engine)
        assert set(after) == set(before), "the same tables"
        for table in before:
            assert set(after[table]["columns"]) == set(before[table]["columns"]), f"{table}: the same columns"


def test_all_the_way_down_leaves_an_empty_database():
    with scratch.database() as (cfg, engine):
        scratch.upgrade(cfg)
        scratch.downgrade(cfg, "base")
        assert set(inspect(engine).get_table_names()) <= {"alembic_version"}
        scratch.upgrade(cfg)
        assert scratch.current(engine) == IDS[-1]


def test_the_application_refuses_a_database_that_is_behind():
    with scratch.database() as (cfg, engine):
        scratch.upgrade(cfg, IDS[-2])
        with pytest.raises(RuntimeError, match="database schema is at revision"):
            migrate.assert_up_to_date(engine)
        scratch.upgrade(cfg)
        migrate.assert_up_to_date(engine)


def test_the_application_refuses_an_empty_database():
    with scratch.database() as (_, engine), pytest.raises(RuntimeError, match="revision none"):
        migrate.assert_up_to_date(engine)


def test_schema_status_reports_both_revisions():
    with scratch.database() as (cfg, engine):
        assert migrate.schema_status(engine) == (None, IDS[-1])
        scratch.upgrade(cfg, IDS[0])
        assert migrate.schema_status(engine) == (IDS[0], IDS[-1])
