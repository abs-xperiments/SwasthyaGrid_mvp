"""Recommendation persistence, human approval, state application and audit.

Approving a recommendation is not a cosmetic status change: it applies the action
to hospital state inside a single transaction, so the next capacity computation
genuinely reflects the operator's decision. Rejecting one changes nothing except
the record that it was rejected. Either way an audit event is written.

Nothing here executes without an authorised human decision, and nothing touches a
patient -- the actions move housekeeping, nurses and equipment.
"""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.engine.capacity import compute_hospital_capacity
from app.engine.optimiser import ProposedAction, ReleasePlan
from app.models import (
    Approval,
    AuditEvent,
    Bed,
    BedState,
    BedStateEvent,
    BlockerType,
    Recommendation,
    RecommendationStatus,
    Resource,
    StaffCapacity,
    User,
    Ward,
)


def _rec_id(scenario: str, run_token: str, index: int) -> str:
    """Unique id per optimiser run.

    Ids must NOT be reused across runs: a later run would otherwise overwrite an
    already-approved recommendation and reset it to PENDING, destroying the record
    of what was actually decided. The hospital is a column, not part of the id.
    """
    return f"REC-{scenario}-{run_token}-{index:02d}"


def write_audit(
    db: Session,
    *,
    actor: str,
    actor_role: str,
    action: str,
    entity_type: str,
    entity_id: str,
    hospital_id: str | None = None,
    before: dict | None = None,
    after: dict | None = None,
) -> AuditEvent:
    """Append an audit event. There is no update or delete path for these rows."""
    event = AuditEvent(
        hospital_id=hospital_id,
        actor=actor,
        actor_role=actor_role,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        before_state=before,
        after_state=after,
        timestamp=datetime.now(UTC),
    )
    db.add(event)
    db.flush()
    return event


def persist_plan(db: Session, plan: ReleasePlan, actor: User | None = None) -> list[Recommendation]:
    """Store a fresh set of recommendations, superseding any earlier pending ones.

    Superseding rather than deleting keeps the audit trail intact: an operator can
    still see what was proposed before the last optimisation run.
    """
    stale = db.scalars(
        select(Recommendation).where(
            Recommendation.hospital_id == plan.hospital_id,
            Recommendation.scenario == plan.scenario,
            Recommendation.status == RecommendationStatus.PENDING,
        )
    ).all()
    for rec in stale:
        rec.status = RecommendationStatus.SUPERSEDED

    created: list[Recommendation] = []
    now = datetime.now(UTC)
    run_token = now.strftime("%m%d%H%M%S")
    for idx, action in enumerate(plan.actions, start=1):
        rec = Recommendation(
            id=_rec_id(plan.scenario, run_token, idx),
            hospital_id=plan.hospital_id,
            scenario=plan.scenario,
            type=action.type,
            priority=action.priority,
            action=action.action,
            target_ward_id=action.ward_id,
            expected_gain_beds=action.expected_gain_beds,
            explanation=action.explanation,
            reason=action.reason,
            confidence=action.confidence,
            status=RecommendationStatus.PENDING,
            created_at=now,
        )
        db.add(rec)
        created.append(rec)

    db.flush()
    write_audit(
        db,
        actor=actor.username if actor else "system",
        actor_role=actor.role.value if actor else "SYSTEM",
        action="OPTIMISATION_RUN",
        entity_type="hospital",
        entity_id=plan.hospital_id,
        hospital_id=plan.hospital_id,
        after={
            "scenario": plan.scenario,
            "solver_status": plan.solver_status,
            "recommendations": len(created),
            "total_gain_beds": plan.total_gain_beds,
            "current_effective_capacity": plan.current_effective_capacity,
            "projected_effective_capacity": plan.projected_effective_capacity,
        },
    )
    return created


def _adjust_resource(db: Session, hospital_id: str, rtype: str, delta: int) -> None:
    res = db.scalar(
        select(Resource).where(
            Resource.hospital_id == hospital_id,
            Resource.type == rtype,
            Resource.ward_id.is_(None),
        )
    )
    if res is not None:
        res.available_qty = max(0, res.available_qty + delta)


def apply_recommendation(db: Session, rec: Recommendation, actor: User) -> dict:
    """Apply an approved action to hospital state. Returns a before/after summary.

    Each action consumes the hospital-level spare pool the optimiser reserved for
    it and updates the ward so the capacity engine will now count those beds as
    usable. This is what makes 'approve' mean something.
    """
    blocker = BlockerType(rec.reason["blocker"])
    bed_ids: list[str] = rec.reason.get("bed_ids", [])
    consumed = rec.reason.get("resources_consumed", {})
    ward = db.get(Ward, rec.target_ward_id) if rec.target_ward_id else None
    beds = list(db.scalars(select(Bed).where(Bed.id.in_(bed_ids)))) if bed_ids else []

    before = {
        "bed_states": {b.id: b.state.value for b in beds},
        "blocker": blocker.value,
    }
    now = datetime.now(UTC)

    if blocker == BlockerType.CLEANING:
        # Housekeeping completes the turnaround; the beds become available.
        for bed in beds:
            db.add(
                BedStateEvent(
                    bed_id=bed.id,
                    previous_state=bed.state.value,
                    new_state=BedState.AVAILABLE.value,
                    reason=f"Terminal cleaning completed (approved by {actor.username})",
                    actor_type="OPERATOR",
                    timestamp=now,
                )
            )
            bed.state = BedState.AVAILABLE
            bed.updated_at = now
        _adjust_resource(db, rec.hospital_id, "CLEANING_TEAM", 0)

    elif blocker == BlockerType.STAFFING:
        # Float nurses join the ward roster, raising its safe staffed bed capacity.
        nurses = int(consumed.get("float_nurses", 0))
        staff = db.scalar(
            select(StaffCapacity).where(
                StaffCapacity.ward_id == rec.target_ward_id,
                StaffCapacity.role == "STAFF_NURSE",
            )
        )
        if staff is not None:
            staff.available_count += nurses
        _adjust_resource(db, rec.hospital_id, "FLOAT_NURSE", -nurses)

    elif blocker == BlockerType.OXYGEN:
        # Portable oxygen points are installed in the ward and leave the spare pool.
        points = int(consumed.get("oxygen_points", 0))
        res = db.scalar(
            select(Resource).where(
                Resource.ward_id == rec.target_ward_id, Resource.type == "OXYGEN_POINT"
            )
        )
        if res is not None:
            res.total_qty += points
            res.available_qty += points
        _adjust_resource(db, rec.hospital_id, "OXYGEN_POINT_SPARE", -points)

    elif blocker == BlockerType.EQUIPMENT:
        monitors = int(consumed.get("monitors", 0))
        res = db.scalar(
            select(Resource).where(
                Resource.ward_id == rec.target_ward_id, Resource.type == "MONITOR"
            )
        )
        if res is not None:
            res.total_qty += monitors
            res.available_qty += monitors
        _adjust_resource(db, rec.hospital_id, "MONITOR_SPARE", -monitors)

    elif blocker == BlockerType.ADMIN_HOLD:
        for bed in beds:
            db.add(
                BedStateEvent(
                    bed_id=bed.id,
                    previous_state=bed.state.value,
                    new_state=BedState.AVAILABLE.value,
                    reason=f"Administrative hold released by {actor.username}",
                    actor_type="OPERATOR",
                    timestamp=now,
                )
            )
            bed.state = BedState.AVAILABLE
            bed.hold_reason = None
            bed.updated_at = now

    db.flush()
    return {
        "before": before,
        "after": {
            "bed_states": {b.id: b.state.value for b in beds},
            "ward_id": ward.id if ward else None,
            "resources_consumed": consumed,
        },
    }


def decide(
    db: Session, rec: Recommendation, actor: User, decision: str, note: str = ""
) -> tuple[bool, int, int, AuditEvent]:
    """Approve or reject a recommendation. Returns (applied, before, after, audit)."""
    capacity_before = compute_hospital_capacity(db, rec.hospital_id).effective_capacity

    approved = decision == "APPROVE"
    state_change: dict = {}
    if approved:
        state_change = apply_recommendation(db, rec, actor)
        rec.status = RecommendationStatus.APPROVED
    else:
        rec.status = RecommendationStatus.REJECTED

    db.add(
        Approval(
            recommendation_id=rec.id,
            actor=actor.username,
            actor_role=actor.role.value,
            decision=rec.status.value,
            note=note,
            timestamp=datetime.now(UTC),
        )
    )
    db.flush()

    capacity_after = compute_hospital_capacity(db, rec.hospital_id).effective_capacity

    audit = write_audit(
        db,
        actor=actor.username,
        actor_role=actor.role.value,
        action="RECOMMENDATION_APPROVED" if approved else "RECOMMENDATION_REJECTED",
        entity_type="recommendation",
        entity_id=rec.id,
        hospital_id=rec.hospital_id,
        before={
            "status": RecommendationStatus.PENDING.value,
            "effective_capacity": capacity_before,
            **({"state": state_change.get("before")} if state_change else {}),
        },
        after={
            "status": rec.status.value,
            "effective_capacity": capacity_after,
            "expected_gain_beds": rec.expected_gain_beds,
            "actual_gain_beds": capacity_after - capacity_before,
            "note": note,
            **({"state": state_change.get("after")} if state_change else {}),
        },
    )
    return approved, capacity_before, capacity_after, audit


def build_release_plan_actions(actions: list[ProposedAction]) -> list[dict]:
    """Small helper used by the simulator to preview actions without persisting."""
    return [
        {
            "type": a.type,
            "ward_id": a.ward_id,
            "ward_name": a.ward_name,
            "action": a.action,
            "expected_gain_beds": a.expected_gain_beds,
            "priority": a.priority,
        }
        for a in actions
    ]
