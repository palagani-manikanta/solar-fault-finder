import hashlib
import secrets
import threading
import time
from collections import deque
from datetime import UTC, datetime, timedelta
from typing import Annotated

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import Cookie, Depends, HTTPException, Response, status
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.models import LoginSession, User

COOKIE = "session"
hasher = PasswordHasher()
# Each password check uses 64 MB of memory, so only a few may run at once.
password_slots = threading.BoundedSemaphore(4)
# Checked when the email is unknown, so that both cases take the same time.
UNKNOWN_USER_HASH = hasher.hash(secrets.token_hex(16))


def hash_password(password: str) -> str:
    with password_slots:
        return hasher.hash(password)


def password_matches(user: User | None, password: str) -> bool:
    try:
        with password_slots:
            hasher.verify(user.password_hash if user else UNKNOWN_USER_HASH, password)
    except VerifyMismatchError:
        return False
    return user is not None


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def start_session(db: Session, user: User, response: Response) -> None:
    settings = get_settings()
    lifetime = timedelta(days=settings.session_days)
    now = datetime.now(UTC)
    token = secrets.token_urlsafe(32)
    db.execute(delete(LoginSession).where(LoginSession.expires_at < now))
    db.add(LoginSession(token_hash=token_hash(token), user_id=user.id, expires_at=now + lifetime))
    db.commit()
    response.set_cookie(
        COOKIE,
        token,
        max_age=int(lifetime.total_seconds()),
        httponly=True,
        secure=settings.secure_cookies,
        samesite="lax",
    )


def end_session(db: Session, token: str | None, response: Response) -> None:
    if token:
        db.execute(delete(LoginSession).where(LoginSession.token_hash == token_hash(token)))
        db.commit()
    response.delete_cookie(COOKIE)


def current_user(
    db: Annotated[Session, Depends(get_db)], session: Annotated[str | None, Cookie()] = None
) -> User:
    user = session and db.scalar(
        select(User)
        .join(LoginSession, LoginSession.user_id == User.id)
        .where(LoginSession.token_hash == token_hash(session), LoginSession.expires_at > datetime.now(UTC))
    )
    if not user:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Sign in first.")
    return user


class LoginLimiter:
    """Slow down password guessing. Kept in memory, so it covers one API process."""

    def __init__(self, tries: int = 5, seconds: int = 300, max_keys: int = 10_000) -> None:
        self.tries = tries
        self.seconds = seconds
        self.max_keys = max_keys
        self.attempts: dict[str, deque[float]] = {}
        self.lock = threading.Lock()

    def start(self, key: str) -> None:
        """Count a try before the password is checked, so tries sent together are all counted."""
        now = time.monotonic()
        with self.lock:
            if len(self.attempts) >= self.max_keys:
                self.attempts = {k: times for k, times in self.attempts.items() if times[-1] > now - self.seconds}
            recent = self.attempts.setdefault(key, deque())
            while recent and recent[0] < now - self.seconds:
                recent.popleft()
            if len(recent) >= self.tries:
                raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many tries. Wait five minutes.")
            recent.append(now)

    def succeeded(self, key: str) -> None:
        with self.lock:
            self.attempts.pop(key, None)


login_limiter = LoginLimiter()
