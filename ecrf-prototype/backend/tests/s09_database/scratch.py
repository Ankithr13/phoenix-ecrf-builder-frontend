"""A throwaway SQLite database for migration tests, separate from the one
the rest of the test run uses."""

import tempfile
from contextlib import contextmanager
from pathlib import Path

from alembic import command
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, inspect, text

from ecrf.storage import migrate


def config_for(url: str):
    cfg = migrate.alembic_config()
    cfg.set_main_option("sqlalchemy.url", url.replace("%", "%%"))
    return cfg


def revisions() -> list:
    """Every migration, oldest first."""
    script = ScriptDirectory.from_config(migrate.alembic_config())
    return list(reversed(list(script.walk_revisions())))


@contextmanager
def database():
    """(alembic config, engine) for an empty database file."""
    with tempfile.TemporaryDirectory(prefix="ecrf-migrate-") as tmp:
        url = f"sqlite:///{Path(tmp) / 'scratch.db'}"
        engine = create_engine(url)
        try:
            yield config_for(url), engine
        finally:
            engine.dispose()


def upgrade(cfg, revision: str = "head") -> None:
    command.upgrade(cfg, revision)


def downgrade(cfg, revision: str) -> None:
    command.downgrade(cfg, revision)


def current(engine) -> str | None:
    with engine.connect() as conn:
        if "alembic_version" not in inspect(conn).get_table_names():
            return None
        return conn.execute(text("SELECT version_num FROM alembic_version")).scalar()


def describe(engine) -> dict:
    """The schema as plain data: tables, columns, keys and indexes. Type
    names are reduced to a family so the same description fits SQLite and
    PostgreSQL."""
    insp = inspect(engine)
    out = {}
    for table in sorted(insp.get_table_names()):
        if table == "alembic_version":
            continue
        pk = insp.get_pk_constraint(table)["constrained_columns"]
        out[table] = {
            "columns": {c["name"]: {"type": family(c["type"]), "nullable": bool(c["nullable"]) and c["name"] not in pk}
                        for c in insp.get_columns(table)},
            "primary_key": pk,
            "foreign_keys": sorted(f"{','.join(fk['constrained_columns'])} -> {fk['referred_table']}."
                                   f"{','.join(fk['referred_columns'])}" for fk in insp.get_foreign_keys(table)),
            "unique": sorted(",".join(u["column_names"]) for u in insp.get_unique_constraints(table)),
            "indexes": sorted(f"{','.join(c for c in i['column_names'] if c)}{' unique' if i['unique'] else ''}"
                              for i in insp.get_indexes(table)),
        }
    return out


def family(sql_type) -> str:
    name = str(sql_type).upper().split("(")[0].strip()
    for key, fam in (("INT", "integer"), ("CHAR", "text"), ("TEXT", "text"), ("CLOB", "text"), ("BOOL", "boolean"),
                     ("DATETIME", "datetime"), ("TIMESTAMP", "datetime"), ("DATE", "date"), ("FLOAT", "number"),
                     ("REAL", "number"), ("NUMERIC", "number"), ("DOUBLE", "number"), ("JSON", "json")):
        if key in name:
            return fam
    return name.lower()
