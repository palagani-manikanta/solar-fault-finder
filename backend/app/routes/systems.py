import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Form, HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.config import get_settings
from app.db import get_db
from app.models import Analysis, System, User
from app.schemas import AnalysisDetail, AnalysisOut, SystemIn, SystemOut
from app.security import current_user
from app.worker import worker_in_api
from fault_model.daily import HEAT_LOSS_PERCENT

router = APIRouter(prefix="/api", tags=["systems"])
Db = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(current_user)]


def own_system(system_id: uuid.UUID, db: Db, user: CurrentUser) -> System:
    system = db.scalar(select(System).where(System.id == system_id, System.user_id == user.id))
    if not system:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "System not found.")
    return system


OwnSystem = Annotated[System, Depends(own_system)]


@router.get("/systems")
def list_systems(db: Db, user: CurrentUser) -> list[SystemOut]:
    rows = db.scalars(select(System).where(System.user_id == user.id).order_by(System.created_at))
    return [SystemOut.model_validate(row) for row in rows]


@router.post("/systems", status_code=status.HTTP_201_CREATED)
def add_system(form: SystemIn, db: Db, user: CurrentUser) -> SystemOut:
    system = System(user_id=user.id, name=form.name)
    db.add(system)
    db.commit()
    db.refresh(system)
    return SystemOut.model_validate(system)


@router.get("/systems/{system_id}")
def get_system(system: OwnSystem) -> SystemOut:
    return SystemOut.model_validate(system)


@router.delete("/systems/{system_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_system(system: OwnSystem, db: Db) -> None:
    db.delete(system)
    db.commit()


@router.get("/systems/{system_id}/analyses")
def list_analyses(system: OwnSystem, db: Db) -> list[AnalysisOut]:
    rows = db.scalars(
        select(Analysis).where(Analysis.system_id == system.id).order_by(Analysis.created_at.desc())
    )
    return [AnalysisOut.model_validate(row) for row in rows]


@router.post("/systems/{system_id}/analyses", status_code=status.HTTP_202_ACCEPTED)
def upload(
    system: OwnSystem,
    db: Db,
    file: UploadFile,
    healthy_from: Annotated[date, Form()],
    healthy_to: Annotated[date, Form()],
    heat_loss_percent: Annotated[float, Form(ge=0, le=1)] = HEAT_LOSS_PERCENT,
) -> AnalysisOut:
    """Store the file and queue it. The worker judges it in the background."""
    if healthy_to < healthy_from:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "The healthy period ends before it starts.")
    limit = get_settings().max_upload_bytes
    content = file.file.read(limit + 1)
    if len(content) > limit:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, f"Files can be up to {limit // 1024**2} MB.")
    if not content.strip():
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "The file is empty.")
    analysis = Analysis(
        system_id=system.id,
        filename="".join(c for c in file.filename or "" if c.isprintable())[:255] or "upload.csv",
        content=content,
        healthy_from=healthy_from,
        healthy_to=healthy_to,
        heat_loss_percent=heat_loss_percent,
    )
    db.add(analysis)
    db.commit()
    db.refresh(analysis)
    worker_in_api.wake.set()
    return AnalysisOut.model_validate(analysis)


@router.get("/analyses/{analysis_id}")
def get_analysis(analysis_id: uuid.UUID, db: Db, user: CurrentUser) -> AnalysisDetail:
    analysis = db.scalar(
        select(Analysis)
        .join(System)
        .where(Analysis.id == analysis_id, System.user_id == user.id)
        .options(selectinload(Analysis.days))
    )
    if not analysis:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Analysis not found.")
    return AnalysisDetail.model_validate(analysis)
