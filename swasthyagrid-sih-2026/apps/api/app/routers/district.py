"""District network endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import User
from app.schemas import DistrictOverview, TransferCandidateOut
from app.security import current_user
from app.services.district import district_overview

router = APIRouter(prefix="/districts", tags=["district"], dependencies=[Depends(current_user)])


@router.get("/{district}/overview", response_model=DistrictOverview)
def overview(
    district: str,
    surge_multiplier: float | None = Query(None, ge=1.0, le=3.0),
    db: Session = Depends(get_db),
) -> DistrictOverview:
    return district_overview(db, district, include_unplaced_from_surge=surge_multiplier)


@router.get("/{district}/transfer-candidates", response_model=list[TransferCandidateOut])
def transfer_candidates(
    district: str,
    surge_multiplier: float | None = Query(None, ge=1.0, le=3.0),
    db: Session = Depends(get_db),
    _: User = Depends(current_user),
) -> list[TransferCandidateOut]:
    """Review prompts only. The platform never initiates a patient transfer."""
    return district_overview(
        db, district, include_unplaced_from_surge=surge_multiplier
    ).transfer_candidates
