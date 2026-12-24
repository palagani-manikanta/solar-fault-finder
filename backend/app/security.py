import hashlib
import secrets
import time
from collections import defaultdict, deque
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
# Checked when the email is unknown, so that both cases take the same time.
UNKNOWN_USER_HASH = hasher.hash(secrets.token_hex(16))


def password_matches(user: User | None, password: str) -> bool:
    try:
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

    def __init__(self, tries: int = 5, seconds: int = 300) -> None:
        self.tries = tries
        self.seconds = seconds
        self.failures: dict[str, deque[float]] = defaultdict(deque)

    def check(self, key: str) -> None:
        recent = self.failures.get(key)
        while recent and recent[0] < time.monotonic() - self.seconds:
            recent.popleft()
        if recent and len(recent) >= self.tries:
            raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many tries. Wait five minutes.")

    def failed(self, key: str) -> None:
        self.failures[key].append(time.monotonic())

    def succeeded(self, key: str) -> None:
        self.failures.pop(key, None)


login_limiter = LoginLimiter()
