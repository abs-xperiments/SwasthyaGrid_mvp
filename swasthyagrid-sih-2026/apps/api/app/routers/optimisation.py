"""Optimisation run, recommendation listing and human approval."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.engine.capacity import compute_hospital_capacity
from app.engine.optimiser import optimise_capacity_release
from app.models import Recommendation, RecommendationStatus, Role, User, Ward
from app.schemas import (
    DecisionRequest,
    DecisionResult,
    OptimisationRequest,
    OptimisationResult,
    RecommendationOut,
    UnactionableOut,
)
from app.security import APPROVAL_ROLES, current_user, require_roles
from app.services.decisions import decide, persist_plan
from app.services.presenters import recommendation_out

router = APIRouter(tags=["optimisation"])

# Surge conditions shift priority towards critical and emergency capability.
SURGE_FOCUS = ("CRITICAL_CARE", "HDU", "EMERGENCY")


def _ward_names(db: Session, hospital_id: str) -> dict[str, str]:
    return {
        w.id: w.name for w in db.scalars(select(Ward).where(Ward.hospital_id == hospital_id)).all()
    }


@router.post("/optimisation/run", response_model=OptimisationResult)
def run_optimisation(
    payload: OptimisationRequest,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
) -> OptimisationResult:
    """Solve for capacity release and persist the resulting recommendations.

    Nothing is executed here. Every recommendation lands as PENDING and needs an
    authorised operator to approve it.
    """
    try:
        cap = compute_hospital_capacity(db, payload.hospital_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    plan = optimise_capacity_release(
        db,
        cap,
        scenario=payload.scenario,
        surge_focus_specialties=SURGE_FOCUS if payload.surge_multiplier > 1.0 else (),
    )
    recs = persist_plan(db, plan, actor=user)
    db.commit()

    names = _ward_names(db, payload.hospital_id)
    return OptimisationResult(
        hospital_id=plan.hospital_id,
        scenario=plan.scenario,
        solver_status=plan.solver_status,
        objective_value=plan.objective_value,
        current_effective_capacity=plan.current_effective_capacity,
        projected_effective_capacity=plan.projected_effective_capacity,
        total_gain_beds=plan.total_gain_beds,
        residual_shadow=plan.residual_shadow,
        recommendations=[recommendation_out(r, names) for r in recs],
        unactionable=[UnactionableOut(**u) for u in plan.unactionable],
        binding_constraints=plan.binding_constraints,
        generated_at=plan.generated_at,
    )


@router.get("/recommendations", response_model=list[RecommendationOut])
def list_recommendations(
    hospital_id: str = Query(...),
    status: str | None = Query(None),
    scenario: str | None = Query(None),
    db: Session = Depends(get_db),
    _: User = Depends(current_user),
) -> list[RecommendationOut]:
    stmt = select(Recommendation).where(Recommendation.hospital_id == hospital_id)
    if status:
        try:
            stmt = stmt.where(Recommendation.status == RecommendationStatus(status.upper()))
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=f"Unknown status: {status}") from exc
    if scenario:
        stmt = stmt.where(Recommendation.scenario == scenario)

    rows = db.scalars(stmt.order_by(Recommendation.priority.desc(), Recommendation.id)).all()
    names = _ward_names(db, hospital_id)
    return [recommendation_out(r, names) for r in rows]


def _decide(
    db: Session, recommendation_id: str, user: User, decision: str, note: str
) -> DecisionResult:
    rec = db.get(Recommendation, recommendation_id)
    if rec is None:
        raise HTTPException(status_code=404, detail=f"Unknown recommendation: {recommendation_id}")
    if rec.status != RecommendationStatus.PENDING:
        raise HTTPException(
            status_code=409,
            detail=(
                f"Recommendation is already {rec.status.value}. "
                "A decision cannot be changed; re-run the optimiser for a fresh plan."
            ),
        )

    applied, before, after, audit = decide(db, rec, user, decision, note)
    db.commit()

    names = _ward_names(db, rec.hospital_id)
    if applied:
        message = (
            f"Approved. Effective capacity {before} -> {after} beds "
            f"({after - before:+d}). Action logged to the audit trail."
        )
    else:
        message = "Rejected. Hospital state is unchanged and the decision is recorded."

    return DecisionResult(
        recommendation=recommendation_out(rec, names),
        applied=applied,
        capacity_before=before,
        capacity_after=after,
        audit_event_id=audit.id,
        message=message,
    )


@router.post("/recommendations/{recommendation_id}/approve", response_model=DecisionResult)
def approve(
    recommendation_id: str,
    payload: DecisionRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(*APPROVAL_ROLES)),
) -> DecisionResult:
    """Approve and apply a recommendation. Restricted to accountable roles."""
    return _decide(db, recommendation_id, user, "APPROVE", payload.note)


@router.post("/recommendations/{recommendation_id}/reject", response_model=DecisionResult)
def reject(
    recommendation_id: str,
    payload: DecisionRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(*APPROVAL_ROLES, Role.DISTRICT_OPERATOR)),
) -> DecisionResult:
    return _decide(db, recommendation_id, user, "REJECT", payload.note)
