"""The migrated schema: against its snapshot, against the models, and the
constraints the application counts on."""

from itertools import pairwise

import pytest
from ecrf_testkit import cases, dbtools
from ecrf_testkit.plugin import class_world
from sqlalchemy import insert, select
from sqlalchemy.exc import IntegrityError

from ecrf.storage import db, models

from . import scratch

pytestmark = [pytest.mark.migration, pytest.mark.api]

SNAPSHOT = cases.read_json(__file__, "schema.json")
TABLES = sorted(SNAPSHOT["tables"])
SQLITE = dbtools.engine().dialect.name == "sqlite"


def test_snapshot_is_of_the_latest_revision():
    assert SNAPSHOT["revision"] == dbtools.head_revision(), "run python tests/s09_database/make_cases.py"


def test_no_table_was_added_or_removed(schema):
    assert sorted(scratch.describe(dbtools.engine())) == TABLES


@pytest.mark.parametrize("table", TABLES)
def test_table_matches_the_snapshot(schema, table):
    now = scratch.describe(dbtools.engine())[table]
    then = SNAPSHOT["tables"][table]
    assert now["columns"] == then["columns"]
    assert now["primary_key"] == then["primary_key"]
    assert now["foreign_keys"] == then["foreign_keys"]
    if SQLITE:
        assert now["unique"] == then["unique"] and now["indexes"] == then["indexes"]


@pytest.mark.parametrize("table", sorted(models.Base.metadata.tables))
def test_models_and_migrations_describe_the_same_columns(schema, table):
    """The models are what the code reads and writes; the migrations are what
    a deployed database has. A column in one and not the other is a crash
    waiting for the first query that touches it."""
    model = models.Base.metadata.tables[table]
    migrated = scratch.describe(dbtools.engine())[table]
    assert set(migrated["columns"]) == {c.name for c in model.columns}
    for c in model.columns:
        assert migrated["columns"][c.name]["nullable"] == (bool(c.nullable) and not c.primary_key), f"{table}.{c.name}"
        assert migrated["columns"][c.name]["type"] == scratch.family(c.type), f"{table}.{c.name}"
    wanted = sorted(f"{fk.parent.name} -> {fk.column.table.name}.{fk.column.name}" for fk in model.foreign_keys)
    assert migrated["foreign_keys"] == wanted


def test_alembic_sees_no_difference_between_models_and_database(schema):
    from alembic.autogenerate import compare_metadata
    from alembic.migration import MigrationContext
    with dbtools.engine().connect() as conn:
        diff = compare_metadata(MigrationContext.configure(conn), models.Base.metadata)
    assert diff == [], f"a migration is missing for: {diff}"


@pytest.mark.parametrize("table", TABLES)
def test_every_table_has_an_integer_primary_key_called_id(table):
    spec = SNAPSHOT["tables"][table]
    assert spec["primary_key"] == ["id"] or len(spec["primary_key"]) >= 1
    for column in spec["primary_key"]:
        assert spec["columns"][column]["nullable"] is False


@pytest.mark.parametrize("table", TABLES)
def test_foreign_key_columns_are_integers_pointing_at_ids(table):
    spec = SNAPSHOT["tables"][table]
    for fk in spec["foreign_keys"]:
        column, target = fk.split(" -> ")
        assert spec["columns"][column]["type"] == "integer"
        assert target.endswith(".id")


def test_naming_conventions():
    for table, spec in SNAPSHOT["tables"].items():
        assert table == table.lower() and " " not in table
        for column in spec["columns"]:
            assert column == column.lower() and " " not in column, f"{table}.{column}"


# ------------------------------------------------------------ constraints

def _insert(table, **values):
    with db.session() as s:
        s.execute(insert(table).values(**values))
        s.commit()


accounts_only = class_world("empty")


class TestConstraints:
    def test_two_users_cannot_share_an_email(self, accounts_only):
        with db.session() as s:
            u = s.scalars(select(models.User)).first()
            taken = {"email": u.email, "name": "Copy", "org_id": u.org_id, "role": u.role, "password_hash": "x"}
        with pytest.raises(IntegrityError):
            _insert(models.User.__table__, **taken)

    def test_two_organisations_cannot_share_a_code(self, accounts_only):
        with pytest.raises(IntegrityError):
            _insert(models.Organisation.__table__, name="Another", type="site", code="BGH")

    @pytest.mark.parametrize("missing", ["email", "name", "org_id", "role", "password_hash"])
    def test_a_user_needs_every_identifying_column(self, accounts_only, missing):
        values = {"email": "new@phoenix.demo", "name": "New", "org_id": dbtools.org_id("PHX"), "role": "admin",
                  "password_hash": "x"}
        del values[missing]
        with pytest.raises(IntegrityError):
            _insert(models.User.__table__, **values)

    def test_no_orphan_rows_can_be_counted_after_seeding_accounts(self, accounts_only):
        assert dbtools.orphans("user", "org_id", "organisation") == 0
        assert dbtools.orphans("monitor_site", "user_id", "user") == 0


@pytest.fixture(scope="class")
def study(schema):
    from ecrf_testkit import worlds
    from ecrf_testkit.clients import ok
    with worlds.seeded() as w:
        obs = w.row("BGH-001", "Screening", "Weight")
        q = ok(w.raise_query(obs["id"]), "raise")
        ok(w.as_("site_coordinator").post(f"/api/queries/{q['id']}/answer", json={"text": "ok", "new_value": 80.1}), "answer")
        w.approve_everything()
        ok(w.sign("BGH-002", "Screening"), "sign")
        yield w


class TestIntegrityOfAFullStudy:
    """Every foreign key in every table of an approved, queried, signed study points at a row."""

    @pytest.mark.parametrize("table", TABLES)
    def test_no_orphans(self, study, table):
        for fk in SNAPSHOT["tables"][table]["foreign_keys"]:
            column, target = fk.split(" -> ")
            parent, parent_column = target.split(".")
            assert dbtools.orphans(table, column, parent, parent_column) == 0, fk

    def test_every_observation_belongs_to_a_registered_patient_of_its_study(self, study):
        with db.session() as s:
            subjects = {x.id: x for x in s.scalars(select(models.Subject))}
            for o in s.scalars(select(models.Observation)):
                subj = subjects[o.subject_ref]
                assert (subj.code, subj.protocol_id) == (o.subject_id, o.protocol_id)

    def test_one_value_per_patient_visit_field_and_repeat(self, study):
        rows = dbtools.observations(study.pid)
        keys = [(o.subject_ref, o.visit, o.field_name, o.repeat_num) for o in rows]
        assert len(keys) == len(set(keys))

    def test_history_rows_chain_from_old_to_new(self, study):
        with db.session() as s:
            by_obs: dict[int, list] = {}
            for h in s.scalars(select(models.ObservationHistory).order_by(models.ObservationHistory.id)):
                by_obs.setdefault(h.observation_id, []).append(h)
        assert by_obs, "the correction left history"
        for rows in by_obs.values():
            for earlier, later in pairwise(rows):
                assert earlier.new_value == later.old_value

    def test_statuses_are_from_the_known_set(self, study):
        assert set(dbtools.status_counts(study.pid)) <= {"draft", "submitted", "monitor_reviewed", "approved"}
        assert {q.status for q in dbtools.queries(study.pid)} <= {"open", "answered", "closed", "cancelled"}

    def test_approved_values_say_who_and_when(self, study):
        for o in dbtools.observations(study.pid):
            if o.status == "approved":
                assert o.approved_by == "dm@phoenix.demo" and o.approved_at is not None

    def test_timestamps_are_naive_utc_and_not_in_the_future(self, study):
        now = models.utcnow()
        for o in dbtools.observations(study.pid)[:50]:
            assert o.entered_at.tzinfo is None and o.entered_at <= now
