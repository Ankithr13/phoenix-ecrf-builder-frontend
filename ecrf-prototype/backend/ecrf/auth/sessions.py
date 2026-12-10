"""Cookie sessions.

The browser holds a random token in an httpOnly cookie; the database holds
only a keyed hash of it (HMAC-SHA256 with SECRET_KEY). Expiry and revocation are checked on every request, and a
disabled account is refused even with a live session."""

import hashlib
import hmac
import secrets
import threading
import time
from collections import deque
from datetime import timedelta

from fastapi import Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from ecrf.config import config
from ecrf.storage.models import User, UserSession, utcnow

COOKIE = "ecrf_session"

# Wrong-password failures per email in the last window, from the login form
# and from the change-password form alike.
#
# Kept in memory, so each server process counts on its own: with
# WEB_CONCURRENCY=N uvicorn workers (or N replicas) an attacker gets up to
# N times LOGIN_MAX_FAILURES guesses per window, and a restart forgets the
# count. Railway's one-service layout runs a single process. Moving the
# counter into the database would close this, but needs a migration.
#
# The dict is bounded, so a flood of made-up addresses cannot grow memory
# without limit: a lookup never adds a key, emails whose failures have all
# expired are dropped, and past _MAX_TRACKED emails the ones with the fewest
# failures go first. A spray of one-off addresses therefore cannot push out
# an account that is close to being locked. Routes run in a thread pool, so
# every change happens under the lock.
_WINDOW_SECONDS = 15 * 60
_MAX_TRACKED = 10_000
_failures: dict[str, deque] = {}
_lock = threading.Lock()


def _hash(token: str) -> str:
    return hmac.new(config.secret_key.encode(), token.encode(), hashlib.sha256).hexdigest()


def _recent(email: str, now: float) -> deque | None:
    """The email's failures inside the window, or None (and no entry) if none."""
    q = _failures.get(email)
    if q is None:
        return None
    cutoff = now - _WINDOW_SECONDS
    while q and q[0] < cutoff:
        q.popleft()
    if not q:
        del _failures[email]
        return None
    return q


def _prune(now: float) -> None:
    for email in list(_failures):
        _recent(email, now)
    if len(_failures) < _MAX_TRACKED:
        return
    # Still full of live entries. Drop the fewest failures first, oldest
    # first among equals, down to 90% of the cap so this runs rarely.
    keep = _MAX_TRACKED * 9 // 10
    by_weight = sorted(_failures, key=lambda e: (len(_failures[e]), _failures[e][-1]))
    for email in by_weight[:len(_failures) - keep]:
        del _failures[email]


def too_many_failures(email: str) -> bool:
    with _lock:
        q = _recent(email, time.monotonic())
        return config.login_max_failures > 0 and q is not None and len(q) >= config.login_max_failures


def record_failure(email: str) -> None:
    with _lock:
        now = time.monotonic()
        q = _recent(email, now)
        if q is None:
            if len(_failures) >= _MAX_TRACKED:
                _prune(now)
            q = _failures[email] = deque()
        q.append(now)


def clear_failures(email: str) -> None:
    with _lock:
        _failures.pop(email, None)


def start(s: Session, user: User, response: Response) -> UserSession:
    token = secrets.token_urlsafe(32)
    row = UserSession(user_id=user.id, token_hash=_hash(token),
                      expires_at=utcnow() + timedelta(hours=config.session_hours))
    user.last_login_at = utcnow()
    s.add(row)
    s.flush()
    response.set_cookie(
        COOKIE, token, max_age=config.session_hours * 3600, httponly=True,
        samesite="lax", secure=config.cookie_secure, path="/",
    )
    return row


def end(s: Session, request: Request, response: Response) -> None:
    token = request.cookies.get(COOKIE)
    if token:
        row = s.scalars(select(UserSession).where(UserSession.token_hash == _hash(token))).first()
        if row and row.revoked_at is None:
            row.revoked_at = utcnow()
    response.delete_cookie(COOKIE, path="/")


def revoke_others(s: Session, user: User, request: Request) -> int:
    """Revoke every live session of the user except the one making this
    request. Used after a password change, so a session opened with the old
    password (a stolen cookie, a shared computer) stops working while the
    person who changed it stays signed in. Returns how many were revoked."""
    token = request.cookies.get(COOKIE)
    keep = _hash(token) if token else None
    rows = s.scalars(select(UserSession).where(
        UserSession.user_id == user.id, UserSession.revoked_at.is_(None))).all()
    now = utcnow()
    revoked = 0
    for row in rows:
        if row.token_hash != keep:
            row.revoked_at = now
            revoked += 1
    return revoked


def user_for_request(s: Session, request: Request) -> User | None:
    token = request.cookies.get(COOKIE)
    if not token:
        return None
    now = utcnow()
    row = s.scalars(select(UserSession).where(
        UserSession.token_hash == _hash(token),
        UserSession.revoked_at.is_(None),
        UserSession.expires_at > now,
    )).first()
    if row is None:
        return None
    user = s.get(User, row.user_id)
    if user is None or not user.is_active:
        return None
    return user
