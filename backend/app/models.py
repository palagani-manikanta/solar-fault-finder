import uuid
from datetime import date, datetime, time

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    String,
    Text,
    Time,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


def new_id() -> Mapped[uuid.UUID]:
    return mapped_column(primary_key=True, default=uuid.uuid4)


def created() -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), server_default=func.now())


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = new_id()
    email: Mapped[str] = mapped_column(String(254), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = created()


class LoginSession(Base):
    """A signed-in browser. Only a hash of its token is stored."""

    __tablename__ = "login_sessions"

    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class System(Base):
    """One solar installation."""

    __tablename__ = "systems"

    id: Mapped[uuid.UUID] = new_id()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(100))
    created_at: Mapped[datetime] = created()

    analyses: Mapped[list["Analysis"]] = relationship(
        back_populates="system", cascade="all, delete-orphan", passive_deletes=True
    )


class Analysis(Base):
    """One uploaded file and the work of judging it. This table is also the job queue."""

    __tablename__ = "analyses"
    __table_args__ = (
        CheckConstraint("status IN ('queued', 'running', 'done', 'failed')", name="analyses_status"),
        Index("analyses_queue", "status", "created_at"),
    )

    id: Mapped[uuid.UUID] = new_id()
    system_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("systems.id", ondelete="CASCADE"), index=True)
    filename: Mapped[str] = mapped_column(String(255))
    content: Mapped[bytes | None] = mapped_column(LargeBinary, deferred=True)
    healthy_from: Mapped[date] = mapped_column(Date)
    healthy_to: Mapped[date] = mapped_column(Date)
    heat_loss_percent: Mapped[float] = mapped_column(Float, server_default="0.4")
    status: Mapped[str] = mapped_column(String(10), default="queued")
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = created()
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    system: Mapped[System] = relationship(back_populates="analyses")
    days: Mapped[list["DayResult"]] = relationship(
        cascade="all, delete-orphan", passive_deletes=True, order_by="DayResult.day"
    )


class DayResult(Base):
    __tablename__ = "day_results"
    __table_args__ = (UniqueConstraint("analysis_id", "day"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    analysis_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("analyses.id", ondelete="CASCADE"))
    day: Mapped[date] = mapped_column(Date)
    verdict: Mapped[str] = mapped_column(String(20))
    sun_hours: Mapped[float] = mapped_column(Float)
    power_ratio: Mapped[float | None] = mapped_column(Float)
    low_share: Mapped[float | None] = mapped_column(Float)
    symptom: Mapped[str | None] = mapped_column(String(40))
    unit: Mapped[str | None] = mapped_column(String(40))
    lost_kwh: Mapped[float] = mapped_column(Float)
    low_from: Mapped[time | None] = mapped_column(Time)
    low_to: Mapped[time | None] = mapped_column(Time)
