"""Liveness, readiness and demo lifecycle."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.models import Hospital, Role, User
from app.schemas import HealthResponse, ReadyResponse
from app.security import require_roles
from app.seed.generator import seed_district

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    s = get_settings()
    return HealthResponse(status="ok", app=s.app_name, demo_mode=s.demo_mode)


@router.get("/ready", response_model=ReadyResponse)
def ready(db: Session = Depends(get_db)) -> ReadyResponse:
    """Readiness means the database answers *and* the demo dataset is loaded."""
    try:
        db.execute(text("select 1"))
    except Exception as exc:  # pragma: no cover - exercised only when Neon is down
        raise HTTPException(status_code=503, detail=f"Database unavailable: {exc}") from exc

    count = db.scalar(select(func.count()).select_from(Hospital)) or 0
    return ReadyResponse(
        status="ready" if count else "degraded",
        database="connected",
        seeded=count > 0,
        hospitals=count,
    )


@router.post("/demo/reset", tags=["demo"])
def reset_demo(
    db: Session = Depends(get_db), user: User = Depends(require_roles(Role.ADMINISTRATOR))
) -> dict:
    """Rebuild the deterministic demo dataset. Used to rehearse or recover mid-demo."""
    settings = get_settings()
    if not settings.demo_mode:
        raise HTTPException(status_code=409, detail="Demo reset is disabled outside DEMO_MODE.")
    counts = seed_district(db)
    db.commit()
    return {"status": "reseeded", "reset_by": user.username, **counts}
