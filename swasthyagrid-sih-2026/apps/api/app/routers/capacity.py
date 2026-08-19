"""Hospital state, effective capacity and Capacity Shadow endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.engine.capacity import (
    BLOCKER_LABELS,
    compute_hospital_capacity,
)
from app.models import Bed, BedStateEvent, Hospital, Resource, Ward
from app.schemas import (
    BedEventOut,
    BedOut,
    CapacityDetail,
    CapacitySummary,
    ResourceOut,
    WardCapacityOut,
)
from app.security import current_user
from app.services.presenters import detail_out, summary_out, ward_out

router = APIRouter(tags=["capacity"], dependencies=[Depends(current_user)])


def _capacity(db: Session, hospital_id: str):
    try:
        return compute_hospital_capacity(db, hospital_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/hospitals", response_model=list[CapacitySummary])
def list_hospitals(db: Session = Depends(get_db)) -> list[CapacitySummary]:
    hospitals = db.scalars(
        select(Hospital)
        .where(Hospital.active.is_(True))
        .order_by(Hospital.is_primary.desc(), Hospital.id)
    ).all()
    return [summary_out(compute_hospital_capacity(db, h.id)) for h in hospitals]


@router.get("/dashboard/summary", response_model=CapacitySummary)
def dashboard_summary(
    hospital_id: str = Query(...), db: Session = Depends(get_db)
) -> CapacitySummary:
    return summary_out(_capacity(db, hospital_id))


@router.get("/dashboard/capacity", response_model=CapacityDetail)
def dashboard_capacity(
    hospital_id: str = Query(...), db: Session = Depends(get_db)
) -> CapacityDetail:
    """Full breakdown: every ward, every blocker, every blocked bed and why."""
    return detail_out(_capacity(db, hospital_id))


@router.get("/hospitals/{hospital_id}/wards", response_model=list[WardCapacityOut])
def hospital_wards(hospital_id: str, db: Session = Depends(get_db)) -> list[WardCapacityOut]:
    return [ward_out(w) for w in _capacity(db, hospital_id).wards]


@router.get("/wards/{ward_id}/beds", response_model=list[BedOut])
def ward_beds(ward_id: str, db: Session = Depends(get_db)) -> list[BedOut]:
    """Raw bed state, annotated with the blocker the engine charged each bed to.

    The operator can always see the underlying state, never just the derived number.
    """
    ward = db.get(Ward, ward_id)
    if ward is None:
        raise HTTPException(status_code=404, detail=f"Unknown ward: {ward_id}")

    cap = _capacity(db, ward.hospital_id)
    blocked = {b.bed_id: b for b in cap.blocked_beds}
    beds = db.scalars(select(Bed).where(Bed.ward_id == ward_id).order_by(Bed.code)).all()

    out: list[BedOut] = []
    for bed in beds:
        b = blocked.get(bed.id)
        out.append(
            BedOut(
                id=bed.id,
                code=bed.code,
                ward_id=bed.ward_id,
                ward_name=ward.name,
                state=bed.state.value,
                blocker=b.blocker.value if b else None,
                blocker_label=BLOCKER_LABELS[b.blocker] if b else None,
                detail=b.detail if b else None,
                requires_oxygen=bed.requires_oxygen,
                requires_monitor=bed.requires_monitor,
                isolation_capable=bed.isolation_capable,
                updated_at=bed.updated_at,
            )
        )
    return out


@router.get("/beds/{bed_id}/events", response_model=list[BedEventOut])
def bed_events(bed_id: str, db: Session = Depends(get_db)) -> list[BedEventOut]:
    events = db.scalars(
        select(BedStateEvent)
        .where(BedStateEvent.bed_id == bed_id)
        .order_by(BedStateEvent.timestamp.desc())
    ).all()
    return [
        BedEventOut(
            bed_id=e.bed_id,
            previous_state=e.previous_state,
            new_state=e.new_state,
            reason=e.reason,
            actor_type=e.actor_type,
            timestamp=e.timestamp,
        )
        for e in events
    ]


@router.get("/hospitals/{hospital_id}/resources", response_model=list[ResourceOut])
def hospital_resources(hospital_id: str, db: Session = Depends(get_db)) -> list[ResourceOut]:
    rows = db.scalars(
        select(Resource).where(Resource.hospital_id == hospital_id).order_by(Resource.type)
    ).all()
    ward_names = {
        w.id: w.name for w in db.scalars(select(Ward).where(Ward.hospital_id == hospital_id)).all()
    }
    return [
        ResourceOut(
            id=r.id,
            type=r.type,
            ward_id=r.ward_id,
            ward_name=ward_names.get(r.ward_id or ""),
            total_qty=r.total_qty,
            available_qty=r.available_qty,
            unit=r.unit,
            status=r.status,
        )
        for r in rows
    ]
