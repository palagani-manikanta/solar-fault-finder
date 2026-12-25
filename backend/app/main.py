from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.routes import auth, systems
from app.worker import worker_in_api


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    if not get_settings().worker_in_api:
        yield
        return
    worker_in_api.start()
    yield
    worker_in_api.stop()


app = FastAPI(title="Solar fault finder", lifespan=lifespan, docs_url="/api/docs", openapi_url="/api/openapi.json")
app.include_router(auth.router)
app.include_router(systems.router)


FORM_OVERHEAD = 10_000  # bytes a form adds around the file


@app.middleware("http")
async def refuse_huge_bodies(request: Request, call_next):
    """Turn away large uploads before they are read. Browsers always send the size."""
    if "transfer-encoding" in request.headers:
        return JSONResponse({"detail": "The request must state its size."}, status_code=411)
    limit = get_settings().max_upload_bytes
    length = request.headers.get("content-length", "")
    if length.isdigit() and int(length) > limit + FORM_OVERHEAD:
        return JSONResponse({"detail": f"Files can be up to {limit // 1024**2} MB."}, status_code=413)
    return await call_next(request)


@app.exception_handler(RequestValidationError)
async def explain_bad_form(request: Request, error: RequestValidationError) -> JSONResponse:
    """Say what is wrong without repeating the input, which may hold a password."""
    detail = [{"loc": item["loc"], "msg": item["msg"]} for item in error.errors()]
    return JSONResponse({"detail": detail}, status_code=422)


@app.get("/api/health", tags=["health"])
def health(db: Annotated[Session, Depends(get_db)]) -> dict[str, str]:
    db.execute(text("SELECT 1"))
    return {"status": "ok"}
