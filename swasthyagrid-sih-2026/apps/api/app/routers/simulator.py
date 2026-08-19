"""Surge simulator.

Runs the *same* engines as normal operations against an inflated demand curve --
there is no separate 'simulation mode' with different rules. That is deliberate:
if the surge view used different maths, it would not tell an operator anything
trustworthy about a real surge.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db import get_db
from app.engine.capacity import compute_hospital_capacity
from app.engine.forecast import (
    expected_releases_by_ward,
    run_forecast,
    scale_to_total,
)
from app.engine.optimiser import optimise_capacity_release, optimise_surge_allocation
from app.models import User
from app.schemas import (
    RecommendationOut,
    SimulationRequest,
    SimulationResult,
    WardAllocationOut,
)
from app.security import current_user
from app.services.decisions import persist_plan
from app.services.district import district_overview
from app.services.presenters import horizon_out, recommendation_out

router = APIRouter(tags=["simulator"])

# Operational surge archetypes for Indian district hospitals. These shape *demand*,
# not treatment: each biases which capability comes under pressure first.
EVENT_TYPES = {
    "GENERIC": ("Generic demand surge", ("CRITICAL_CARE", "HDU", "EMERGENCY")),
    "DENGUE": ("Seasonal fever / dengue surge", ("GENERAL_MEDICINE", "PAEDIATRICS", "HDU")),
    "HEATWAVE": ("Heatwave", ("EMERGENCY", "GENERAL_MEDICINE", "CRITICAL_CARE")),
    "FLOOD": ("Flood / displacement", ("EMERGENCY", "GENERAL_MEDICINE", "PAEDIATRICS")),
    "RESPIRATORY": ("Respiratory outbreak", ("ISOLATION", "HDU", "CRITICAL_CARE")),
    "MASS_CASUALTY": ("Mass-casualty incident", ("EMERGENCY", "CRITICAL_CARE", "SURGERY")),
}


@router.post("/simulator/run", response_model=SimulationResult)
def run_simulation(
    payload: SimulationRequest,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
) -> SimulationResult:
    if payload.event_type not in EVENT_TYPES:
        raise HTTPException(
            status_code=422,
            detail=f"Unknown event type. Expected one of: {', '.join(EVENT_TYPES)}",
        )
    try:
        cap = compute_hospital_capacity(db, payload.hospital_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    label, focus = EVENT_TYPES[payload.event_type]
    multiplier = 1.0 + payload.surge_pct / 100.0
    scenario = f"{payload.event_type}_{payload.surge_pct}"

    baseline_fc = run_forecast(db, payload.hospital_id, cap.effective_capacity)
    surged_fc = run_forecast(
        db, payload.hospital_id, cap.effective_capacity, surge_multiplier=multiplier
    )

    def pick(fc):
        return next(
            (h for h in fc.horizons if h.horizon_hours == payload.horizon_hours), fc.horizons[0]
        )

    base_h, surge_h = pick(baseline_fc), pick(surged_fc)

    # Capacity available over the horizon is not just what is usable right now:
    # patients are discharged too. Credit each ward with the beds it expects to
    # release, capped at what housekeeping can actually turn around in the window.
    releases = expected_releases_by_ward(db, payload.hospital_id, payload.horizon_hours)
    extra_capacity = scale_to_total(releases, surge_h.expected_usable_releases)

    allocation = optimise_surge_allocation(
        db,
        cap,
        expected_admissions=surge_h.expected_admissions,
        horizon_hours=payload.horizon_hours,
        surge_multiplier=multiplier,
        extra_capacity_by_ward=extra_capacity,
        scenario=scenario,
    )

    # Re-solve capacity release with the surge's clinical focus, so the operator
    # sees how the recommended actions change -- not just that the numbers moved.
    plan = optimise_capacity_release(db, cap, scenario=scenario, surge_focus_specialties=focus)
    recs = persist_plan(db, plan, actor=user)
    db.commit()

    ward_names = {w.ward_id: w.ward_name for w in cap.wards}
    unplaced = sum(allocation.unallocated.values())
    transfers = (
        district_overview(
            db, cap.district, include_unplaced_from_surge=multiplier
        ).transfer_candidates
        if unplaced
        else []
    )

    narrative = (
        f"{label} at +{payload.surge_pct}%: expected admissions over {payload.horizon_hours}h rise "
        f"from {base_h.expected_admissions} to {surge_h.expected_admissions}. "
        f"{allocation.protected_reserve_held} protected emergency/critical beds are held back. "
    )
    if unplaced:
        crit = allocation.unallocated.get("CRITICAL", 0)
        narrative += (
            f"{unplaced} patient{'' if unplaced == 1 else 's'} cannot be safely placed "
            f"in-house ({crit} critical); {len(transfers)} district transfer "
            f"review{'' if len(transfers) == 1 else 's'} raised for human decision."
        )
    else:
        narrative += "All forecast demand can be absorbed in-house without touching reserves."

    return SimulationResult(
        hospital_id=payload.hospital_id,
        event_type=payload.event_type,
        surge_pct=payload.surge_pct,
        surge_multiplier=multiplier,
        horizon_hours=payload.horizon_hours,
        baseline=horizon_out(base_h),
        surged=horizon_out(surge_h),
        demand_by_acuity=allocation.demand,
        allocated_by_acuity=allocation.allocated,
        unallocated_by_acuity=allocation.unallocated,
        allocations=[
            WardAllocationOut(
                ward_id=a.ward_id,
                ward_name=a.ward_name,
                specialty=a.specialty,
                assigned_critical=a.assigned_critical,
                assigned_high=a.assigned_high,
                assigned_routine=a.assigned_routine,
                capacity_used=a.capacity_used,
                capacity_available=a.capacity_available,
                protected_reserve=a.protected_reserve,
            )
            for a in allocation.allocations
        ],
        protected_reserve_held=allocation.protected_reserve_held,
        solver_status=allocation.solver_status,
        reason=allocation.reason,
        recommendations=[
            RecommendationOut(**recommendation_out(r, ward_names).model_dump()) for r in recs
        ],
        transfer_candidates=transfers,
        narrative=narrative,
    )
