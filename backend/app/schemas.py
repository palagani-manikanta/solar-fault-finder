import uuid
from datetime import date, datetime, time
from typing import Annotated

from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints


class Out(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class Credentials(BaseModel):
    email: EmailStr
    password: str = Field(min_length=10, max_length=200)


class UserOut(Out):
    id: uuid.UUID
    email: str


class SystemIn(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100, pattern=r"^[^\x00-\x1f]+$")]


class SystemOut(Out):
    id: uuid.UUID
    name: str
    created_at: datetime


class AnalysisOut(Out):
    id: uuid.UUID
    system_id: uuid.UUID
    filename: str
    healthy_from: date
    healthy_to: date
    heat_loss_percent: float
    status: str
    error: str | None
    created_at: datetime
    finished_at: datetime | None


class DayOut(Out):
    day: date
    verdict: str
    sun_hours: float
    power_ratio: float | None
    low_share: float | None
    symptom: str | None
    unit: str | None
    lost_kwh: float
    low_from: time | None
    low_to: time | None


class AnalysisDetail(AnalysisOut):
    days: list[DayOut]
