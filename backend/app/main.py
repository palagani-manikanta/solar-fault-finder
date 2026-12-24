from typing import Annotated

from fastapi import Depends, FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.routes import auth, systems

app = FastAPI(title="Solar fault finder", docs_url="/api/docs", openapi_url="/api/openapi.json")
app.include_router(auth.router)
app.include_router(systems.router)


FORM_OVERHEAD = 10_000  # bytes a form adds around the file


@app.middleware("http")
async def refuse_huge_bodies(request: Request, call_next):
    """Turn away large uploads before they are read."""
    limit = get_settings().max_upload_bytes
    length = request.headers.get("content-length", "")
    if length.isdigit() and int(length) > limit + FORM_OVERHEAD:
        return JSONResponse({"detail": f"Files can be up to {limit // 1024**2} MB."}, status_code=413)
    return await call_next(request)


@app.get("/api/health", tags=["health"])
def health(db: Annotated[Session, Depends(get_db)]) -> dict[str, str]:
    db.execute(text("SELECT 1"))
    return {"status": "ok"}
