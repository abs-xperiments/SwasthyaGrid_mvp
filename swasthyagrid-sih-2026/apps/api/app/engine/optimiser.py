"""Constraint optimisation over hospital capacity, using OR-Tools CP-SAT.

Two models, both deterministic and both explainable:

1. `optimise_capacity_release` -- given the Capacity Shadow and the hospital's
   spare pools (housekeeping teams, float nurses, portable oxygen points, spare
   monitors), decide which blocked beds to unblock to recover the most usable
   capacity where it matters most.

2. `optimise_surge_allocation` -- given forecast admissions by acuity, allocate
   them to compatible wards without consuming protected emergency/critical
   reserves, and surface whatever cannot be safely absorbed.

The solver picks the allocation; it does not decide policy. Every result carries a
machine-readable reason object naming the constraints that bound it and the
alternatives it rejected, and nothing is executed without human approval.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime

from ortools.sat.python import cp_model
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.engine.capacity import BLOCKER_ACTIONABLE, BLOCKER_LABELS, HospitalCapacity
from app.models import BlockerType, Resource

# Scaling factor keeping the CP-SAT objective in integers.
_ACUITY_SCALE = 100

# Deploying a float nurse has a real organisational cost; without a penalty the
# solver would happily move nurses for zero net gain.
_NURSE_DEPLOY_COST = 40


def _is_are(count: int) -> str:
    return "is" if count == 1 else "are"


def _remain(count: int) -> str:
    return "remains" if count == 1 else "remain"


def _n(count: int, singular: str, plural: str | None = None) -> str:
    """Pluralise for operator-facing text. Ops staff read these lines aloud on a
    round; "1 bed(s)" is the kind of detail that makes software look unfinished."""
    word = singular if count == 1 else (plural or f"{singular}s")
    return f"{count} {word}"


_ACTION_LABELS = {
    BlockerType.CLEANING: "Prioritise terminal cleaning",
    BlockerType.STAFFING: "Redeploy nursing capacity",
    BlockerType.OXYGEN: "Issue oxygen points",
    BlockerType.EQUIPMENT: "Issue monitoring equipment",
    BlockerType.ADMIN_HOLD: "Release administrative hold",
}


@dataclass
class ProposedAction:
    """One optimiser-selected action, ready to become a Recommendation row."""

    type: str
    blocker: BlockerType
    ward_id: str
    ward_name: str
    beds: list[str]
    expected_gain_beds: int
    priority: int
    action: str
    explanation: str
    reason: dict
    confidence: str


@dataclass
class ReleasePlan:
    hospital_id: str
    scenario: str
    solver_status: str
    objective_value: int
    total_gain_beds: int
    current_effective_capacity: int
    projected_effective_capacity: int
    residual_shadow: int
    actions: list[ProposedAction]
    unactionable: list[dict] = field(default_factory=list)
    binding_constraints: list[str] = field(default_factory=list)
    generated_at: datetime = field(default_factory=lambda: datetime.now(UTC))


@dataclass
class WardAllocation:
    ward_id: str
    ward_name: str
    specialty: str
    assigned_critical: int
    assigned_high: int
    assigned_routine: int
    capacity_used: int
    capacity_available: int
    protected_reserve: int


@dataclass
class SurgePlan:
    hospital_id: str
    scenario: str
    solver_status: str
    surge_multiplier: float
    horizon_hours: int
    demand: dict[str, int]
    allocated: dict[str, int]
    unallocated: dict[str, int]
    allocations: list[WardAllocation]
    protected_reserve_held: int
    reason: dict
    generated_at: datetime = field(default_factory=lambda: datetime.now(UTC))


def _spare_pools(db: Session, hospital_id: str) -> dict[str, int]:
    rows = db.scalars(select(Resource).where(Resource.hospital_id == hospital_id)).all()
    pools = {r.type: r.available_qty for r in rows if r.ward_id is None}
    return {
        "cleaning_teams": pools.get("CLEANING_TEAM", 0),
        "float_nurses": pools.get("FLOAT_NURSE", 0),
        "spare_oxygen": pools.get("OXYGEN_POINT_SPARE", 0),
        "spare_monitors": pools.get("MONITOR_SPARE", 0),
    }


# --------------------------------------------------------------------------
# Model 1 -- capacity release
# --------------------------------------------------------------------------
def optimise_capacity_release(
    db: Session,
    capacity: HospitalCapacity,
    scenario: str = "BASELINE",
    beds_per_cleaning_team: int = 2,
    surge_focus_specialties: tuple[str, ...] = (),
) -> ReleasePlan:
    """Choose which shadow beds to recover, subject to the hospital's spare pools."""
    pools = _spare_pools(db, capacity.hospital_id)
    wards_by_id = {w.ward_id: w for w in capacity.wards}

    model = cp_model.CpModel()

    # One binary per blocked bed: do we take the action that unblocks it?
    x: dict[str, cp_model.IntVar] = {}
    bed_meta: dict[str, tuple[str, BlockerType]] = {}
    unactionable: list[dict] = []

    for blocked in capacity.blocked_beds:
        if not BLOCKER_ACTIONABLE[blocked.blocker]:
            unactionable.append(
                {
                    "bed_id": blocked.bed_id,
                    "ward_id": blocked.ward_id,
                    "ward_name": blocked.ward_name,
                    "blocker": blocked.blocker.value,
                    "blocker_label": BLOCKER_LABELS[blocked.blocker],
                    "detail": blocked.detail,
                    "why_no_action": (
                        "Requires an engineering work order; cannot be resolved by "
                        "reallocating operational resources in this window."
                        if blocked.blocker == BlockerType.MAINTENANCE
                        else "Held deliberately for infection control; releasing it is a "
                        "clinical policy decision, not an optimisation."
                    ),
                }
            )
            continue
        x[blocked.bed_id] = model.new_bool_var(f"release_{blocked.bed_id}")
        bed_meta[blocked.bed_id] = (blocked.ward_id, blocked.blocker)

    def beds_with(blocker: BlockerType, ward_id: str | None = None) -> list[str]:
        return [
            bid
            for bid, (wid, b) in bed_meta.items()
            if b == blocker and (ward_id is None or wid == ward_id)
        ]

    # -- Housekeeping capacity ------------------------------------------------
    cleaning_capacity = pools["cleaning_teams"] * beds_per_cleaning_team
    cleaning_beds = beds_with(BlockerType.CLEANING)
    if cleaning_beds:
        model.add(sum(x[b] for b in cleaning_beds) <= cleaning_capacity)

    # -- Nursing: lumpy. A deployed nurse covers up to `beds_per_nurse` beds. --
    nurse_vars: dict[str, cp_model.IntVar] = {}
    for ward in capacity.wards:
        ward_staff_beds = beds_with(BlockerType.STAFFING, ward.ward_id)
        if not ward_staff_beds:
            continue
        max_nurses = min(
            pools["float_nurses"],
            -(-len(ward_staff_beds) // max(1, ward.beds_per_nurse)),  # ceil division
        )
        n = model.new_int_var(0, max_nurses, f"nurses_{ward.ward_id}")
        nurse_vars[ward.ward_id] = n
        model.add(sum(x[b] for b in ward_staff_beds) <= n * ward.beds_per_nurse)
    if nurse_vars:
        model.add(sum(nurse_vars.values()) <= pools["float_nurses"])

    # -- Portable oxygen points and spare monitors ---------------------------
    oxygen_beds = beds_with(BlockerType.OXYGEN)
    if oxygen_beds:
        model.add(sum(x[b] for b in oxygen_beds) <= pools["spare_oxygen"])
    monitor_beds = beds_with(BlockerType.EQUIPMENT)
    if monitor_beds:
        model.add(sum(x[b] for b in monitor_beds) <= pools["spare_monitors"])

    # -- Objective: recover capacity where clinical acuity and pressure are highest
    terms = []
    for bid, (wid, blocker) in bed_meta.items():
        ward = wards_by_id[wid]
        value = ward.acuity_weight * _ACUITY_SCALE + int(ward.effective_occupancy)
        if surge_focus_specialties and ward.specialty in surge_focus_specialties:
            value += 2 * _ACUITY_SCALE
        # A bed released by cleaning is available sooner than one waiting on a
        # redeployed nurse, so break ties towards the faster action.
        if blocker == BlockerType.CLEANING:
            value += 10
        terms.append(value * x[bid])
    for n in nurse_vars.values():
        terms.append(-_NURSE_DEPLOY_COST * n)
    model.maximize(sum(terms))

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = 10.0
    solver.parameters.num_workers = 4
    solver.parameters.random_seed = 42
    status = solver.solve(model)
    status_name = solver.status_name(status)

    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        # Fail safe: propose nothing rather than invent an action.
        return ReleasePlan(
            hospital_id=capacity.hospital_id,
            scenario=scenario,
            solver_status=status_name,
            objective_value=0,
            total_gain_beds=0,
            current_effective_capacity=capacity.effective_capacity,
            projected_effective_capacity=capacity.effective_capacity,
            residual_shadow=capacity.capacity_shadow,
            actions=[],
            unactionable=unactionable,
            binding_constraints=[
                "Solver returned no feasible plan; no recommendation is being made."
            ],
        )

    # -- Read the solution back and group it into operator-level actions -----
    selected: dict[tuple[str, BlockerType], list[str]] = {}
    for bid, var in x.items():
        if solver.value(var):
            wid, blocker = bed_meta[bid]
            selected.setdefault((wid, blocker), []).append(bid)

    binding: list[str] = []
    used_cleaning = sum(len(v) for (_, b), v in selected.items() if b == BlockerType.CLEANING)
    used_oxygen = sum(len(v) for (_, b), v in selected.items() if b == BlockerType.OXYGEN)
    used_monitors = sum(len(v) for (_, b), v in selected.items() if b == BlockerType.EQUIPMENT)
    used_nurses = sum(solver.value(n) for n in nurse_vars.values())

    if cleaning_beds and used_cleaning == cleaning_capacity < len(cleaning_beds):
        binding.append(
            f"Housekeeping throughput: {_n(pools['cleaning_teams'], 'team')} can turn around "
            f"{_n(cleaning_capacity, 'bed')} in this window, but {len(cleaning_beds)} "
            "are awaiting cleaning."
        )
    if oxygen_beds and used_oxygen == pools["spare_oxygen"] < len(oxygen_beds):
        binding.append(
            f"Portable oxygen: {_n(pools['spare_oxygen'], 'spare point')} available against "
            f"{_n(len(oxygen_beds), 'oxygen-blocked bed')}."
        )
    if monitor_beds and used_monitors == pools["spare_monitors"] < len(monitor_beds):
        binding.append(
            f"Monitoring equipment: {_n(pools['spare_monitors'], 'spare monitor')} available "
            f"against {_n(len(monitor_beds), 'equipment-blocked bed')}."
        )
    if nurse_vars and used_nurses == pools["float_nurses"]:
        unstaffed = sum(len(beds_with(BlockerType.STAFFING, w)) for w in nurse_vars)
        released = sum(len(v) for (_, b), v in selected.items() if b == BlockerType.STAFFING)
        if released < unstaffed:
            binding.append(
                f"Nursing float pool: all {_n(pools['float_nurses'], 'available nurse')} "
                f"already committed; {_n(unstaffed - released, 'bed')} "
                f"{_remain(unstaffed - released)} unstaffed."
            )

    actions: list[ProposedAction] = []
    for (wid, blocker), beds in sorted(
        selected.items(), key=lambda kv: (-wards_by_id[kv[0][0]].acuity_weight, kv[0][0])
    ):
        ward = wards_by_id[wid]
        gain = len(beds)
        nurses_used = solver.value(nurse_vars[wid]) if blocker == BlockerType.STAFFING else 0

        if blocker == BlockerType.CLEANING:
            action = f"Assign housekeeping to {_n(gain, 'bed')} in {ward.ward_name}"
            explanation = (
                f"{_n(gain, 'bed')} in {ward.ward_name} {_is_are(gain)} physically empty but "
                f"awaiting terminal cleaning. Housekeeping capacity is available in this window, "
                f"and the ward is "
                f"running at {ward.effective_occupancy}% effective occupancy."
            )
        elif blocker == BlockerType.STAFFING:
            action = (
                f"Redeploy {_n(nurses_used, 'float nurse')} to {ward.ward_name} "
                f"to open {_n(gain, 'bed')}"
            )
            explanation = (
                f"{ward.ward_name} is staffed for {ward.staffed_bed_capacity} of "
                f"{ward.bed_capacity} beds ({ward.nurses_available}/{ward.nurses_required} nurses "
                f"on shift at 1:{ward.beds_per_nurse}). Assigning {_n(nurses_used, 'nurse')} from "
                f"the float pool restores {_n(gain, 'usable bed')} without breaching the "
                f"sanctioned ratio."
            )
        elif blocker == BlockerType.OXYGEN:
            action = f"Issue {_n(gain, 'portable oxygen point')} to {ward.ward_name}"
            explanation = (
                f"{_n(gain, 'bed')} in {ward.ward_name} meet every other requirement but have "
                f"no free oxygen point ({ward.oxygen_points_free} of "
                f"{ward.oxygen_points_total} free). "
                f"Central stores hold spare portable points."
            )
        elif blocker == BlockerType.EQUIPMENT:
            action = f"Allocate {_n(gain, 'spare cardiac monitor')} to {ward.ward_name}"
            explanation = (
                f"{_n(gain, 'bed')} in {ward.ward_name} cannot accept an admission without "
                f"monitoring "
                f"({ward.monitors_free} of {ward.monitors_total} free). Biomedical stores hold a "
                f"spare unit."
            )
        else:
            action = f"Release administrative hold on {_n(gain, 'bed')} in {ward.ward_name}"
            explanation = (
                f"{_n(gain, 'bed')} in {ward.ward_name} {_is_are(gain)} held administratively "
                f"rather than clinically. Releasing the hold requires administrator authorisation."
            )

        reason = {
            "solver": "CP-SAT",
            "solver_status": status_name,
            "objective_value": int(solver.objective_value),
            "blocker": blocker.value,
            "blocker_label": BLOCKER_LABELS[blocker],
            "ward_id": ward.ward_id,
            "ward_specialty": ward.specialty,
            "bed_ids": sorted(beds),
            "expected_gain_beds": gain,
            "resources_consumed": {
                "cleaning_team_slots": gain if blocker == BlockerType.CLEANING else 0,
                "float_nurses": nurses_used,
                "oxygen_points": gain if blocker == BlockerType.OXYGEN else 0,
                "monitors": gain if blocker == BlockerType.EQUIPMENT else 0,
            },
            "constraints_satisfied": [
                "Bed is physically vacant and not under maintenance",
                "Ward specialty and care standard match the bed",
                "Sanctioned nurse:bed ratio is preserved after the action",
                "Protected emergency/critical reserves are untouched",
            ],
            "binding_constraints": binding,
            "ward_state": {
                "occupied": ward.occupied,
                "bed_capacity": ward.bed_capacity,
                "effective_capacity": ward.effective_capacity,
                "capacity_shadow": ward.capacity_shadow,
                "effective_occupancy_pct": ward.effective_occupancy,
                "acuity_weight": ward.acuity_weight,
            },
            "scenario": scenario,
            "requires_human_approval": True,
        }

        actions.append(
            ProposedAction(
                type=f"RELEASE_{blocker.value}",
                blocker=blocker,
                ward_id=ward.ward_id,
                ward_name=ward.ward_name,
                beds=sorted(beds),
                expected_gain_beds=gain,
                priority=ward.acuity_weight,
                action=action,
                explanation=explanation,
                reason=reason,
                confidence="HIGH" if blocker == BlockerType.CLEANING else "MEDIUM",
            )
        )

    actions.sort(key=lambda a: (-a.priority, -a.expected_gain_beds, a.ward_id))
    total_gain = sum(a.expected_gain_beds for a in actions)

    return ReleasePlan(
        hospital_id=capacity.hospital_id,
        scenario=scenario,
        solver_status=status_name,
        objective_value=int(solver.objective_value),
        total_gain_beds=total_gain,
        current_effective_capacity=capacity.effective_capacity,
        projected_effective_capacity=capacity.effective_capacity + total_gain,
        residual_shadow=capacity.capacity_shadow - total_gain,
        actions=actions,
        unactionable=unactionable,
        binding_constraints=binding,
    )


# --------------------------------------------------------------------------
# Model 2 -- surge allocation
# --------------------------------------------------------------------------
# Acuity mix of emergency admissions, and what each class requires of a ward.
ACUITY_MIX = {"CRITICAL": 0.08, "HIGH": 0.22, "ROUTINE": 0.70}
_ACUITY_VALUE = {"CRITICAL": 1000, "HIGH": 300, "ROUTINE": 100}


def _ward_accepts(ward, acuity: str) -> bool:
    """Hard clinical-compatibility rules. Violating these is never optimised away."""
    if acuity == "CRITICAL":
        # Critical admissions need a monitored, oxygen-equipped critical area.
        return ward.specialty in ("CRITICAL_CARE", "HDU", "EMERGENCY") and ward.oxygen_capable
    if acuity == "HIGH":
        return ward.oxygen_capable and ward.specialty not in ("OBSTETRICS", "PAEDIATRICS")
    return ward.specialty not in ("CRITICAL_CARE",)


def optimise_surge_allocation(
    db: Session,
    capacity: HospitalCapacity,
    expected_admissions: int,
    horizon_hours: int,
    surge_multiplier: float,
    extra_capacity_by_ward: dict[str, int] | None = None,
    scenario: str = "SURGE",
) -> SurgePlan:
    """Allocate forecast admissions to compatible wards without touching reserves."""
    extra = extra_capacity_by_ward or {}
    demand = {a: int(round(expected_admissions * share)) for a, share in ACUITY_MIX.items()}

    model = cp_model.CpModel()
    wards = capacity.wards

    # y[ward][acuity] = patients of that acuity placed in that ward.
    y: dict[tuple[str, str], cp_model.IntVar] = {}
    for ward in wards:
        avail = ward.assignable_capacity + extra.get(ward.ward_id, 0)
        for acuity in ACUITY_MIX:
            upper = avail if _ward_accepts(ward, acuity) else 0
            y[(ward.ward_id, acuity)] = model.new_int_var(
                0, max(0, upper), f"y_{ward.ward_id}_{acuity}"
            )

    # Hard constraint: a ward cannot take more than its assignable capacity, which
    # already excludes the protected emergency/critical reserve.
    for ward in wards:
        avail = ward.assignable_capacity + extra.get(ward.ward_id, 0)
        model.add(sum(y[(ward.ward_id, a)] for a in ACUITY_MIX) <= max(0, avail))

    # Cannot place more of an acuity class than is forecast to arrive.
    for acuity, count in demand.items():
        model.add(sum(y[(w.ward_id, acuity)] for w in wards) <= count)

    # Prefer placing the sickest patients, and prefer wards built for them.
    terms = []
    for ward in wards:
        for acuity in ACUITY_MIX:
            fit = ward.acuity_weight if acuity in ("CRITICAL", "HIGH") else (6 - ward.acuity_weight)
            terms.append((_ACUITY_VALUE[acuity] + fit) * y[(ward.ward_id, acuity)])
    model.maximize(sum(terms))

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = 10.0
    solver.parameters.num_workers = 4
    solver.parameters.random_seed = 42
    status = solver.solve(model)
    status_name = solver.status_name(status)

    allocations: list[WardAllocation] = []
    allocated = dict.fromkeys(ACUITY_MIX, 0)

    if status in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        for ward in wards:
            crit = solver.value(y[(ward.ward_id, "CRITICAL")])
            high = solver.value(y[(ward.ward_id, "HIGH")])
            routine = solver.value(y[(ward.ward_id, "ROUTINE")])
            allocated["CRITICAL"] += crit
            allocated["HIGH"] += high
            allocated["ROUTINE"] += routine
            if crit or high or routine:
                allocations.append(
                    WardAllocation(
                        ward_id=ward.ward_id,
                        ward_name=ward.ward_name,
                        specialty=ward.specialty,
                        assigned_critical=crit,
                        assigned_high=high,
                        assigned_routine=routine,
                        capacity_used=crit + high + routine,
                        capacity_available=ward.assignable_capacity + extra.get(ward.ward_id, 0),
                        protected_reserve=ward.protected_reserve,
                    )
                )

    unallocated = {a: demand[a] - allocated[a] for a in ACUITY_MIX}

    reason = {
        "solver": "CP-SAT",
        "solver_status": status_name,
        "horizon_hours": horizon_hours,
        "surge_multiplier": surge_multiplier,
        "demand_by_acuity": demand,
        "allocated_by_acuity": allocated,
        "unallocated_by_acuity": unallocated,
        "hard_constraints": [
            "Critical admissions placed only in monitored, oxygen-equipped critical areas",
            "High-acuity admissions placed only in oxygen-capable wards",
            "Ward allocation never exceeds derived effective capacity",
            f"{sum(w.protected_reserve for w in wards)} protected emergency/critical "
            "reserve beds excluded from allocation",
        ],
        "requires_human_approval": True,
    }

    return SurgePlan(
        hospital_id=capacity.hospital_id,
        scenario=scenario,
        solver_status=status_name,
        surge_multiplier=surge_multiplier,
        horizon_hours=horizon_hours,
        demand=demand,
        allocated=allocated,
        unallocated=unallocated,
        allocations=allocations,
        protected_reserve_held=sum(w.protected_reserve for w in wards),
        reason=reason,
    )
