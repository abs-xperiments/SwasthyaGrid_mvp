"""Pydantic request/response models. No patient-identifying fields, anywhere."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    status: str
    app: str
    demo_mode: bool
    version: str = "0.1.0"


class ReadyResponse(BaseModel):
    status: str
    database: str
    seeded: bool
    hospitals: int


# -- auth ------------------------------------------------------------------
class LoginRequest(BaseModel):
    username: str
    password: str


class UserOut(BaseModel):
    id: str
    username: str
    full_name: str
    role: str
    hospital_id: str | None
    can_approve: bool


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


# -- capacity --------------------------------------------------------------
class BlockerBreakdown(BaseModel):
    blocker: str
    label: str
    count: int
    actionable: bool


class BlockedBedOut(BaseModel):
    bed_id: str
    code: str
    ward_id: str
    ward_name: str
    blocker: str
    blocker_label: str
    detail: str


class WardCapacityOut(BaseModel):
    ward_id: str
    ward_name: str
    specialty: str
    bed_capacity: int
    occupied: int
    physical_vacant: int
    effective_capacity: int
    capacity_shadow: int
    assignable_capacity: int
    protected_reserve: int
    occupancy_rate: float
    effective_occupancy: float
    staffed_bed_capacity: int
    nurses_available: int
    nurses_required: int
    beds_per_nurse: int
    oxygen_points_total: int
    oxygen_points_free: int
    monitors_total: int
    monitors_free: int
    acuity_weight: int
    oxygen_capable: bool
    isolation_capable: bool
    blockers: list[BlockerBreakdown]


class CapacitySummary(BaseModel):
    hospital_id: str
    hospital_name: str
    district: str
    facility_type: str
    is_primary: bool
    total_beds: int
    occupied: int
    physical_vacant: int
    effective_capacity: int
    capacity_shadow: int
    assignable_capacity: int
    occupancy_rate: float
    effective_occupancy: float
    shadow_rate: float
    blockers: list[BlockerBreakdown]
    generated_at: datetime
    data_quality_warnings: list[str]
    demo_data: bool = True


class CapacityDetail(CapacitySummary):
    wards: list[WardCapacityOut]
    blocked_beds: list[BlockedBedOut]


# -- beds / resources ------------------------------------------------------
class BedOut(BaseModel):
    id: str
    code: str
    ward_id: str
    ward_name: str
    state: str
    blocker: str | None
    blocker_label: str | None
    detail: str | None
    requires_oxygen: bool
    requires_monitor: bool
    isolation_capable: bool
    updated_at: datetime


class BedEventOut(BaseModel):
    bed_id: str
    previous_state: str
    new_state: str
    reason: str
    actor_type: str
    timestamp: datetime


class ResourceOut(BaseModel):
    id: str
    type: str
    ward_id: str | None
    ward_name: str | None
    total_qty: int
    available_qty: int
    unit: str
    status: str


# -- forecast --------------------------------------------------------------
class ForecastPoint(BaseModel):
    timestamp: datetime
    arrivals: float
    admissions: float
    is_actual: bool


class HorizonOut(BaseModel):
    horizon_hours: int
    expected_arrivals: int
    expected_admissions: int
    expected_releases: int
    expected_usable_releases: int
    projected_effective_capacity: int
    projected_shortfall: int
    hours_of_headroom: float
    risk: str


class ForecastQualityOut(BaseModel):
    selected_model: str
    baseline_mae: float
    learned_mae: float | None
    validation_hours: int
    history_hours: int
    quality: str
    note: str


class ForecastOut(BaseModel):
    hospital_id: str
    generated_at: datetime
    surge_multiplier: float
    horizons: list[HorizonOut]
    series: list[ForecastPoint]
    quality: ForecastQualityOut
    releases_by_ward: dict[str, int]
    demo_data: bool = True


# -- optimisation / recommendations ---------------------------------------
class OptimisationRequest(BaseModel):
    hospital_id: str
    scenario: str = "BASELINE"
    surge_multiplier: float = Field(default=1.0, ge=1.0, le=3.0)


class RecommendationOut(BaseModel):
    id: str
    hospital_id: str
    scenario: str
    type: str
    priority: int
    action: str
    target_ward_id: str | None
    target_ward_name: str | None
    expected_gain_beds: int
    explanation: str
    reason: dict
    confidence: str
    status: str
    created_at: datetime


class UnactionableOut(BaseModel):
    bed_id: str
    ward_id: str
    ward_name: str
    blocker: str
    blocker_label: str
    detail: str
    why_no_action: str


class OptimisationResult(BaseModel):
    hospital_id: str
    scenario: str
    solver: str = "OR-Tools CP-SAT"
    solver_status: str
    objective_value: int
    current_effective_capacity: int
    projected_effective_capacity: int
    total_gain_beds: int
    residual_shadow: int
    recommendations: list[RecommendationOut]
    unactionable: list[UnactionableOut]
    binding_constraints: list[str]
    generated_at: datetime


class DecisionRequest(BaseModel):
    note: str = ""


class DecisionResult(BaseModel):
    recommendation: RecommendationOut
    applied: bool
    capacity_before: int
    capacity_after: int
    audit_event_id: int
    message: str


# -- simulator -------------------------------------------------------------
class SimulationRequest(BaseModel):
    hospital_id: str
    surge_pct: int = Field(default=25, ge=0, le=100)
    event_type: str = "GENERIC"
    # 24h is the window that informs surge planning: at 12h the discharge wave
    # still absorbs most of the extra demand.
    horizon_hours: int = 24


class WardAllocationOut(BaseModel):
    ward_id: str
    ward_name: str
    specialty: str
    assigned_critical: int
    assigned_high: int
    assigned_routine: int
    capacity_used: int
    capacity_available: int
    protected_reserve: int


class SimulationResult(BaseModel):
    hospital_id: str
    event_type: str
    surge_pct: int
    surge_multiplier: float
    horizon_hours: int
    baseline: HorizonOut
    surged: HorizonOut
    demand_by_acuity: dict[str, int]
    allocated_by_acuity: dict[str, int]
    unallocated_by_acuity: dict[str, int]
    allocations: list[WardAllocationOut]
    protected_reserve_held: int
    solver_status: str
    reason: dict
    recommendations: list[RecommendationOut]
    transfer_candidates: list[TransferCandidateOut]
    narrative: str


# -- district --------------------------------------------------------------
class DistrictHospitalOut(BaseModel):
    hospital_id: str
    hospital_name: str
    facility_type: str
    latitude: float
    longitude: float
    is_primary: bool
    total_beds: int
    occupied: int
    physical_vacant: int
    effective_capacity: int
    capacity_shadow: int
    assignable_capacity: int
    occupancy_rate: float
    effective_occupancy: float
    pressure: str
    critical_capacity: int
    isolation_capacity: int


class TransferCandidateOut(BaseModel):
    id: str
    source_hospital_id: str
    source_hospital_name: str
    target_hospital_id: str
    target_hospital_name: str
    specialty: str
    acuity_class: str
    patients_under_review: int
    distance_km: float
    review_reason: str
    constraints_satisfied: list[str]
    decision_required_by: str


class DistrictOverview(BaseModel):
    district: str
    hospitals: list[DistrictHospitalOut]
    total_beds: int
    total_effective_capacity: int
    total_capacity_shadow: int
    transfer_candidates: list[TransferCandidateOut]
    generated_at: datetime
    demo_data: bool = True


# -- audit -----------------------------------------------------------------
class AuditEventOut(BaseModel):
    id: int
    hospital_id: str | None
    actor: str
    actor_role: str
    action: str
    entity_type: str
    entity_id: str
    before_state: dict | None
    after_state: dict | None
    timestamp: datetime


SimulationResult.model_rebuild()
