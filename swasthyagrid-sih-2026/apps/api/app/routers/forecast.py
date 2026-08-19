"""Forecast endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.db import get_db
from app.engine.capacity import compute_hospital_capacity
from app.engine.forecast import run_forecast
from app.schemas import ForecastOut
from app.security import current_user
from app.services.presenters import forecast_out

router = APIRouter(tags=["forecast"], dependencies=[Depends(current_user)])


@router.get("/forecast", response_model=ForecastOut)
def get_forecast(
    hospital_id: str = Query(...),
    surge_multiplier: float = Query(1.0, ge=1.0, le=3.0),
    db: Session = Depends(get_db),
) -> ForecastOut:
    try:
        cap = compute_hospital_capacity(db, hospital_id)
        result = run_forecast(
            db, hospital_id, cap.effective_capacity, surge_multiplier=surge_multiplier
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return forecast_out(result)
