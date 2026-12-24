from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import User
from app.schemas import Credentials, UserOut
from app.security import current_user, end_session, hasher, login_limiter, password_matches, start_session

router = APIRouter(prefix="/api/auth", tags=["auth"])
Db = Annotated[Session, Depends(get_db)]


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(form: Credentials, response: Response, db: Db) -> UserOut:
    user = User(email=form.email.lower(), password_hash=hasher.hash(form.password))
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "This email already has an account.") from None
    start_session(db, user, response)
    return UserOut.model_validate(user)


@router.post("/login")
def login(form: Credentials, response: Response, db: Db) -> UserOut:
    email = form.email.lower()
    login_limiter.check(email)
    user = db.scalar(select(User).where(User.email == email))
    if not password_matches(user, form.password):
        login_limiter.failed(email)
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Wrong email or password.")
    login_limiter.succeeded(email)
    start_session(db, user, response)
    return UserOut.model_validate(user)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(response: Response, db: Db, session: Annotated[str | None, Cookie()] = None) -> None:
    end_session(db, session, response)


@router.get("/me")
def me(user: Annotated[User, Depends(current_user)]) -> UserOut:
    return UserOut.model_validate(user)
