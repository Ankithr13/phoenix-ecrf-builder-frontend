from contextlib import contextmanager

from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import Session, sessionmaker

from ecrf.config import config
from ecrf.storage.models import ECRFVersion, Protocol

IS_SQLITE = config.database_url.startswith("sqlite")

if IS_SQLITE:
    _engine = create_engine(config.database_url, connect_args={"check_same_thread": False})
else:
    # pool_pre_ping drops connections the server closed while idle, which
    # happens on hosted Postgres after a quiet period.
    _engine = create_engine(
        config.database_url,
        pool_pre_ping=True,
        pool_size=config.db_pool_size,
        max_overflow=config.db_max_overflow,
        pool_recycle=1800,
    )
SessionLocal = sessionmaker(bind=_engine, expire_on_commit=False)


def engine():
    return _engine


def ping() -> bool:
    try:
        with _engine.connect() as c:
            c.execute(text("SELECT 1"))
        return True
    except Exception:
        return False


@contextmanager
def session() -> Session:
    s = SessionLocal()
    try:
        yield s
        s.commit()
    except Exception:
        s.rollback()
        raise
    finally:
        s.close()


def get_session():
    """FastAPI dependency."""
    s = SessionLocal()
    try:
        yield s
    finally:
        s.close()


def latest_version(s: Session, protocol_id: int) -> ECRFVersion | None:
    return s.scalars(
        select(ECRFVersion)
        .where(ECRFVersion.protocol_id == protocol_id)
        .order_by(ECRFVersion.version.desc())
        .limit(1)
    ).first()


class FormLocked(Exception):
    """A version was about to be added after the form was locked."""


def lock_protocol_row(s: Session, protocol_id: int) -> None:
    """Serialise locking and saving a version for one protocol. Postgres
    takes a row lock; SQLite already allows one writer at a time."""
    s.execute(select(Protocol.id).where(Protocol.id == protocol_id).with_for_update())


def save_version(s: Session, protocol: Protocol, content: dict, created_by: str,
                 note: str | None = None) -> ECRFVersion:
    """Insert a NEW version row. Never updates an existing one. Refuses once
    the form is locked, so an extraction queued before the lock cannot
    push the locked version off the top."""
    lock_protocol_row(s, protocol.id)
    prev = latest_version(s, protocol.id)
    if prev and prev.state == "locked":
        raise FormLocked(f"protocol {protocol.id} is locked at version {prev.version}")
    v = ECRFVersion(
        protocol_id=protocol.id,
        protocol_hash=protocol.text_hash,
        version=(prev.version + 1) if prev else 1,
        content=content,
        created_by=created_by,
        note=note,
    )
    s.add(v)
    s.flush()
    return v


def locked_version(s: Session, protocol_id: int) -> ECRFVersion | None:
    """The locked version, if the protocol is locked. Review and extraction
    refuse once a version is locked, so it is always also the latest."""
    v = latest_version(s, protocol_id)
    return v if v and v.state == "locked" else None
