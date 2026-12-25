import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from alembic import command
from fastapi.testclient import TestClient
from sqlalchemy import select, update

from app import worker
from app.config import Settings
from app.main import app
from app.models import Analysis, LoginSession
from conftest import PASSWORD

SAMPLE = Path(__file__).parents[2] / "web/public/example.csv"
HEALTHY = {"healthy_from": "2022-01-25", "healthy_to": "2022-02-07"}


def add_system(client: TestClient) -> str:
    return client.post("/api/systems", json={"name": "Roof"}).json()["id"]


def upload(client: TestClient, system: str, content: bytes, form: dict = HEALTHY):
    return client.post(f"/api/systems/{system}/analyses", files={"file": ("roof.csv", content)}, data=form)


def test_migrations_match_the_models(database, migrations):
    command.check(migrations)


def test_health(factory):
    assert TestClient(app).get("/api/health").json() == {"status": "ok"}


def test_sign_in_and_out(client):
    assert client.get("/api/auth/me").json()["email"] == "a@example.com"
    client.post("/api/auth/logout")
    assert client.get("/api/auth/me").status_code == 401
    assert client.post("/api/auth/login", json={"email": "A@example.com", "password": PASSWORD}).status_code == 200
    assert client.get("/api/auth/me").status_code == 200


def test_signed_out_token_stops_working(client):
    token = client.cookies["session"]
    client.post("/api/auth/logout")
    other = TestClient(app, cookies={"session": token})
    assert other.get("/api/auth/me").status_code == 401


def test_expired_session_is_refused(client, factory):
    with factory() as db:
        db.execute(update(LoginSession).values(expires_at=datetime.now(UTC) - timedelta(seconds=1)))
        db.commit()
    assert client.get("/api/auth/me").status_code == 401


def test_same_email_cannot_register_twice(client):
    again = client.post("/api/auth/register", json={"email": "A@Example.com", "password": PASSWORD})
    assert again.status_code == 409


def test_password_guessing_is_slowed(client):
    wrong = {"email": "a@example.com", "password": "not the password"}
    statuses = [client.post("/api/auth/login", json=wrong).status_code for _ in range(6)]
    assert statuses == [401] * 5 + [429]


def test_guesses_sent_together_are_all_counted(client):
    wrong = {"email": "a@example.com", "password": "not the password"}
    with ThreadPoolExecutor(12) as pool:
        statuses = list(pool.map(lambda _: client.post("/api/auth/login", json=wrong).status_code, range(12)))
    assert sorted(statuses) == [401] * 5 + [429] * 7


def test_broken_characters_in_a_password_are_refused(client):
    body = '{"email": "a@example.com", "password": "\\ud800 long password"}'
    response = client.post("/api/auth/login", content=body, headers={"content-type": "application/json"})
    assert response.status_code == 422
    assert "long password" not in response.text


@pytest.mark.parametrize("path", ["/api/systems", "/api/auth/me"])
def test_signed_out_visitors_see_nothing(factory, path):
    assert TestClient(app).get(path).status_code == 401


def test_other_people_cannot_reach_my_data(client, sign_in):
    system = add_system(client)
    analysis = upload(client, system, b"timestamp\n").json()["id"]
    stranger = sign_in("b@example.com")
    assert stranger.get("/api/systems").json() == []
    assert stranger.get(f"/api/systems/{system}").status_code == 404
    assert stranger.get(f"/api/systems/{system}/analyses").status_code == 404
    assert stranger.get(f"/api/analyses/{analysis}").status_code == 404
    assert stranger.delete(f"/api/systems/{system}").status_code == 404
    assert upload(stranger, system, b"x").status_code == 404


def test_upload_is_judged_in_the_background(client, factory):
    system = add_system(client)
    response = upload(client, system, SAMPLE.read_bytes())
    assert response.status_code == 202
    url = f"/api/analyses/{response.json()['id']}"
    assert client.get(url).json()["status"] == "queued"

    assert worker.run_once(factory) is True
    result = client.get(url).json()
    assert result["status"] == "done"
    verdicts = {day["day"]: day["verdict"] for day in result["days"]}
    assert verdicts["2022-03-16"] == "fault"
    assert min(verdicts) > HEALTHY["healthy_to"]
    with factory() as db:
        assert db.scalar(select(Analysis.content)) is None
    assert worker.run_once(factory) is False


def test_heat_loss_is_checked_saved_and_used(client, factory):
    system = add_system(client)
    assert upload(client, system, b"x", HEALTHY | {"heat_loss_percent": "-0.4"}).status_code == 422
    assert upload(client, system, b"x", HEALTHY | {"heat_loss_percent": "nan"}).status_code == 422
    ids = [upload(client, system, SAMPLE.read_bytes(), HEALTHY | extra).json()["id"] for extra in ({}, {"heat_loss_percent": "0.2"})]
    while worker.run_once(factory):
        pass
    default, thin_film = (client.get(f"/api/analyses/{id}").json() for id in ids)
    assert (default["heat_loss_percent"], thin_film["heat_loss_percent"]) == (0.4, 0.2)
    assert [day["power_ratio"] for day in default["days"]] != [day["power_ratio"] for day in thin_film["days"]]
    assert all((day["low_from"] is not None) == (day["verdict"] == "fault") for day in default["days"])


def test_bad_file_fails_with_a_clear_reason(client, factory):
    analysis = upload(client, add_system(client), b"timestamp,irradiance\n2026-01-01 10:00,500\n").json()["id"]
    worker.run_once(factory)
    result = client.get(f"/api/analyses/{analysis}").json()
    assert (result["status"], result["error"]) == ("failed", "The file needs voltage and current columns.")


def test_unexpected_errors_are_hidden(client, factory, monkeypatch):
    def explode(_):
        raise RuntimeError("secret detail")

    monkeypatch.setattr(worker, "read_readings", explode)
    analysis = upload(client, add_system(client), b"x").json()["id"]
    worker.run_once(factory)
    assert client.get(f"/api/analyses/{analysis}").json()["error"] == "Something went wrong on our side."


def test_two_workers_never_take_the_same_job(client, factory):
    system = add_system(client)
    first, second = (upload(client, system, b"x").json()["id"] for _ in range(2))
    with factory() as one, factory() as two:
        held = one.scalar(
            select(Analysis).where(Analysis.status == "queued").order_by(Analysis.created_at).limit(1).with_for_update()
        )
        assert str(held.id) == first
        assert str(worker.claim_next(two)) == second
        assert worker.claim_next(two) is None


def test_job_of_a_dead_worker_is_tried_again_then_given_up(client, factory):
    analysis = upload(client, add_system(client), b"x").json()["id"]
    for attempt in (1, 2, 3):
        with factory() as db:
            worker.requeue_stuck(db)
            assert str(worker.claim_next(db)) == analysis, attempt
            db.execute(update(Analysis).values(started_at=datetime.now(UTC) - timedelta(hours=1)))
            db.commit()
    with factory() as db:
        worker.requeue_stuck(db)
    assert client.get(f"/api/analyses/{analysis}").json()["status"] == "failed"


def test_upload_limits(client, monkeypatch):
    from app.config import get_settings

    system = add_system(client)
    assert upload(client, system, b" ").status_code == 422
    backwards = {"healthy_from": "2022-02-07", "healthy_to": "2022-01-25"}
    assert upload(client, system, b"x", backwards).status_code == 422
    monkeypatch.setattr(get_settings(), "max_upload_bytes", 100)
    assert upload(client, system, b"x" * 101).status_code == 413
    assert upload(client, system, b"x" * 20_000).status_code == 413


def test_upload_without_a_stated_size_is_refused(client):
    system = add_system(client)
    response = client.post(f"/api/systems/{system}/analyses", content=iter([b"x"]))
    assert response.status_code == 411


def test_deleting_a_system_deletes_its_results(client, factory):
    system = add_system(client)
    upload(client, system, SAMPLE.read_bytes())
    worker.run_once(factory)
    assert client.delete(f"/api/systems/{system}").status_code == 204
    with factory() as db:
        assert db.scalar(select(Analysis)) is None


def test_worker_inside_the_api_judges_an_upload(client):
    inside = worker.worker_in_api
    system = add_system(client)
    waiting = upload(client, system, SAMPLE.read_bytes()).json()["id"]
    inside.start()
    try:
        assert wait_until_finished(client, waiting) == "done"
        later = upload(client, system, SAMPLE.read_bytes()).json()["id"]
        assert wait_until_finished(client, later) == "done"
    finally:
        inside.stop()
    assert not inside.thread.is_alive()


def wait_until_finished(client: TestClient, analysis: str) -> str:
    for _ in range(100):
        status = client.get(f"/api/analyses/{analysis}").json()["status"]
        if status in ("done", "failed"):
            return status
        time.sleep(0.1)
    return "too slow"


@pytest.mark.parametrize("given", ["postgres://a:b@host/db", "postgresql://a:b@host/db", "postgresql+psycopg://a:b@host/db"])
def test_database_address_gets_the_driver(given):
    assert Settings(database_url=given).database_url == "postgresql+psycopg://a:b@host/db"
