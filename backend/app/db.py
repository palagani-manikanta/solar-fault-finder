from collections.abc import Iterator
from functools import lru_cache

from sqlalchemy import NullPool, create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.config import get_settings


@lru_cache
def session_factory() -> sessionmaker[Session]:
    settings = get_settings()
    # An open connection would keep a host from putting the database to sleep.
    options = {"poolclass": NullPool} if settings.worker_in_api else {"pool_pre_ping": True}
    engine = create_engine(settings.database_url, **options)
    return sessionmaker(engine, expire_on_commit=False)


def get_db() -> Iterator[Session]:
    with session_factory()() as db:
        yield db
