"""Background worker: takes queued uploads one at a time and judges them."""

import logging
import signal
import threading
import uuid
from dataclasses import asdict
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session, sessionmaker

from app.config import get_settings
from app.csv_reader import read_readings
from app.db import session_factory
from app.models import Analysis, DayResult
from fault_model.daily import AnalysisError, judge_days

log = logging.getLogger("worker")

MAX_ATTEMPTS = 3
STUCK_AFTER = timedelta(minutes=10)


def requeue_stuck(db: Session) -> None:
    """Put back jobs whose worker died. Give up on one that keeps failing this way."""
    stuck = (Analysis.status == "running", Analysis.started_at < datetime.now(UTC) - STUCK_AFTER)
    db.execute(
        update(Analysis)
        .where(*stuck, Analysis.attempts >= MAX_ATTEMPTS)
        .values(status="failed", error="Something went wrong on our side.", finished_at=datetime.now(UTC))
    )
    db.execute(update(Analysis).where(*stuck, Analysis.attempts < MAX_ATTEMPTS).values(status="queued"))
    db.commit()


def claim_next(db: Session) -> uuid.UUID | None:
    """Take the oldest queued job. SKIP LOCKED lets several workers run side by side."""
    job = db.scalar(
        select(Analysis)
        .where(Analysis.status == "queued")
        .order_by(Analysis.created_at)
        .limit(1)
        .with_for_update(skip_locked=True)
    )
    if job is None:
        db.rollback()
        return None
    job.status = "running"
    job.attempts += 1
    job.started_at = datetime.now(UTC)
    db.commit()
    return job.id


def process(db: Session, job_id: uuid.UUID) -> None:
    job = db.get_one(Analysis, job_id)
    try:
        verdicts = judge_days(
            read_readings(job.content or b""),
            job.healthy_from,
            job.healthy_to,
            heat_loss_percent=job.heat_loss_percent,
        )
        if not verdicts:
            raise AnalysisError("The file has no days outside the healthy period.")
        job.days = [DayResult(**asdict(verdict)) for verdict in verdicts]
        job.status = "done"
    except AnalysisError as error:
        job.status, job.error = "failed", str(error)
    except Exception:
        log.exception("analysis %s failed", job_id)
        job.status, job.error = "failed", "Something went wrong on our side."
    job.content = None  # the raw file is not needed after this
    job.finished_at = datetime.now(UTC)
    db.commit()
    log.info("analysis %s %s", job_id, job.status)


def run_once(factory: sessionmaker[Session]) -> bool:
    """Process one job. Returns False when the queue is empty."""
    with factory() as db:
        requeue_stuck(db)
        job_id = claim_next(db)
        if job_id is None:
            return False
        process(db, job_id)
        return True


class WorkerInApi:
    """Runs jobs in a thread of the API. It works when told to, instead of asking the database all the time."""

    def __init__(self) -> None:
        self.wake = threading.Event()
        self.stopping = threading.Event()
        self.thread: threading.Thread | None = None

    def start(self) -> None:
        self.stopping.clear()
        self.thread = threading.Thread(target=self.run, name="worker", daemon=True)
        self.thread.start()

    def stop(self) -> None:
        self.stopping.set()
        self.wake.set()
        if self.thread:
            self.thread.join(timeout=5)

    def run(self) -> None:
        # Once at the start for waiting jobs, and once later for a job that a restart cut off.
        self.work()
        if self.wait(timeout=STUCK_AFTER.total_seconds() + 5):
            self.work()
        while self.wait():
            self.work()

    def wait(self, timeout: float | None = None) -> bool:
        """Wait for an upload or the timeout. False means the API is closing."""
        self.wake.wait(timeout)
        self.wake.clear()
        return not self.stopping.is_set()

    def work(self) -> None:
        try:
            while not self.stopping.is_set() and run_once(session_factory()):
                pass
        except Exception:
            log.exception("could not reach the queue")


worker_in_api = WorkerInApi()


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    stop = threading.Event()
    for name in (signal.SIGTERM, signal.SIGINT):
        signal.signal(name, lambda *_: stop.set())
    log.info("worker started")
    while not stop.is_set():
        try:
            busy = run_once(session_factory())
        except Exception:
            log.exception("could not reach the queue")
            busy = False
        if not busy:
            stop.wait(get_settings().worker_poll_seconds)
    log.info("worker stopped")


if __name__ == "__main__":
    main()
