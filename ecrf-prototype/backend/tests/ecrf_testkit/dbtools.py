"""Read-only database helpers for assertions, and the one wipe.

Tests change data through the API, as a person would. These helpers only
look, so an assertion can check what was really stored and not only what
the API chose to report."""

from sqlalchemy import func, inspect, select, text

from ecrf.auth import sessions
from ecrf.storage import db
from ecrf.storage.models import (
    Base,
    Notification,
    Observation,
    ObservationHistory,
    Organisation,
    Query,
    Signoff,
    Subject,
    User,
    UserAccessEvent,
)


def engine():
    """The application's engine. Its name differs between branches
    (a function on one, a module attribute on the other)."""
    made = getattr(db, "engine", None)
    return made() if callable(made) else db._engine


def wipe() -> None:
    """Empty every table and forget login failures. The schema stays."""
    with engine().begin() as conn:
        for table in reversed(Base.metadata.sorted_tables):
            conn.execute(table.delete())
    sessions._failures.clear()


def count(model, *where) -> int:
    with db.session() as s:
        q = select(func.count()).select_from(model)
        for clause in where:
            q = q.where(clause)
        return s.scalar(q)


def table_counts() -> dict[str, int]:
    """Rows in every table, by table name. A cheap fingerprint of the
    database: a read-only request must leave it unchanged."""
    out = {}
    with engine().connect() as conn:
        for table in Base.metadata.sorted_tables:
            out[table.name] = conn.execute(select(func.count()).select_from(table)).scalar()
    return out


def changed_tables(before: dict[str, int], after: dict[str, int], ignore: tuple[str, ...] = ()) -> dict[str, tuple[int, int]]:
    return {name: (before[name], after[name]) for name in before
            if name not in ignore and before[name] != after[name]}


def org_id(code: str) -> int:
    with db.session() as s:
        return s.scalars(select(Organisation.id).where(Organisation.code == code)).one()


def org_ids() -> dict[str, int]:
    with db.session() as s:
        return {o.code: o.id for o in s.scalars(select(Organisation))}


def user_id(email: str) -> int:
    with db.session() as s:
        return s.scalars(select(User.id).where(User.email == email)).one()


def subject_ref(protocol_id: int, code: str) -> int:
    with db.session() as s:
        return s.scalars(select(Subject.id).where(Subject.protocol_id == protocol_id, Subject.code == code)).one()


def observations(protocol_id: int, subject: str | None = None, visit: str | None = None,
                 field: str | None = None) -> list[Observation]:
    with db.session() as s:
        q = select(Observation).where(Observation.protocol_id == protocol_id)
        if subject:
            q = q.where(Observation.subject_id == subject)
        if visit:
            q = q.where(Observation.visit == visit)
        if field:
            q = q.where(Observation.field_name == field)
        return list(s.scalars(q.order_by(Observation.subject_id, Observation.visit,
                                         Observation.field_name, Observation.repeat_num)))


def observation_history(observation_id: int) -> list[ObservationHistory]:
    with db.session() as s:
        return list(s.scalars(select(ObservationHistory).where(ObservationHistory.observation_id == observation_id)
                              .order_by(ObservationHistory.id)))


def queries(protocol_id: int, status: str | None = None) -> list[Query]:
    with db.session() as s:
        q = select(Query).where(Query.protocol_id == protocol_id)
        if status:
            q = q.where(Query.status == status)
        return list(s.scalars(q.order_by(Query.id)))


def signoffs(protocol_id: int) -> list[Signoff]:
    with db.session() as s:
        return list(s.scalars(select(Signoff).where(Signoff.protocol_id == protocol_id).order_by(Signoff.id)))


def notifications(email: str) -> list[Notification]:
    with db.session() as s:
        uid = s.scalars(select(User.id).where(User.email == email)).one()
        return list(s.scalars(select(Notification).where(Notification.user_id == uid).order_by(Notification.id)))


def access_events(email: str | None = None) -> list[UserAccessEvent]:
    with db.session() as s:
        q = select(UserAccessEvent)
        if email:
            uid = s.scalars(select(User.id).where(User.email == email)).one()
            q = q.where(UserAccessEvent.user_id == uid)
        return list(s.scalars(q.order_by(UserAccessEvent.id)))


def status_counts(protocol_id: int) -> dict[str, int]:
    """How many values are in each workflow status."""
    with db.session() as s:
        rows = s.execute(select(Observation.status, func.count()).where(Observation.protocol_id == protocol_id)
                         .group_by(Observation.status)).all()
        return dict(rows)


def table_names() -> list[str]:
    return sorted(inspect(engine()).get_table_names())


def columns(table: str) -> dict[str, dict]:
    return {c["name"]: c for c in inspect(engine()).get_columns(table)}


def indexes(table: str) -> list[dict]:
    return inspect(engine()).get_indexes(table)


def foreign_keys(table: str) -> list[dict]:
    return inspect(engine()).get_foreign_keys(table)


def unique_constraints(table: str) -> list[dict]:
    return inspect(engine()).get_unique_constraints(table)


def alembic_revision() -> str | None:
    with engine().connect() as conn:
        return conn.execute(text("SELECT version_num FROM alembic_version")).scalar()


def head_revision() -> str:
    """The newest migration in the repository, read from the migration files."""
    from alembic.script import ScriptDirectory

    from ecrf.storage import migrate
    return ScriptDirectory.from_config(migrate.alembic_config()).get_current_head()


def orphans(child_table: str, child_column: str, parent_table: str, parent_column: str = "id") -> int:
    """Rows in child whose non-null foreign key points at no parent row."""
    sql = (f'SELECT COUNT(*) FROM "{child_table}" c WHERE c."{child_column}" IS NOT NULL AND NOT EXISTS '
           f'(SELECT 1 FROM "{parent_table}" p WHERE p."{parent_column}" = c."{child_column}")')
    with engine().connect() as conn:
        return conn.execute(text(sql)).scalar()
