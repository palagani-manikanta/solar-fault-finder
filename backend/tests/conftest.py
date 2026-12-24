import os
from pathlib import Path

import pytest

os.environ.setdefault("DATABASE_URL", "postgresql+psycopg://postgres:dev@localhost:5433/solar_test")
os.environ["SECURE_COOKIES"] = "false"

from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app.db import session_factory  # noqa: E402
from app.main import app  # noqa: E402
from app.security import login_limiter  # noqa: E402

BACKEND = Path(__file__).parents[1]
PASSWORD = "a long password"


@pytest.fixture(scope="session")
def migrations() -> Config:
    return Config(BACKEND / "alembic.ini")


@pytest.fixture(scope="session")
def database(migrations):
    if not os.environ["DATABASE_URL"].endswith("_test"):
        pytest.exit("Tests empty the database, so its name must end in _test.")
    command.upgrade(migrations, "head")


@pytest.fixture
def factory(database):
    make = session_factory()
    with make() as db:
        db.execute(text("TRUNCATE users CASCADE"))
        db.commit()
    login_limiter.attempts.clear()
    return make


@pytest.fixture
def sign_in(factory):
    def make(email: str = "a@example.com") -> TestClient:
        client = TestClient(app)
        response = client.post("/api/auth/register", json={"email": email, "password": PASSWORD})
        assert response.status_code == 201
        return client

    return make


@pytest.fixture
def client(sign_in) -> TestClient:
    return sign_in()
