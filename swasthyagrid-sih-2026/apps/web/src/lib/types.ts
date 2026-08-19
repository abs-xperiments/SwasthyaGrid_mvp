/** Mirrors the FastAPI Pydantic schemas. Keep in sync with apps/api/app/schemas.py. */

export type BlockerBreakdown = {
  blocker: string;
  label: string;
  count: number;
  actionable: boolean;
};

export type CapacitySummary = {
  hospital_id: string;
  hospital_name: string;
  district: string;
  facility_type: string;
  is_primary: boolean;
  total_beds: number;
  occupied: number;
  physical_vacant: number;
  effective_capacity: number;
  capacity_shadow: number;
  assignable_capacity: number;
  occupancy_rate: number;
  effective_occupancy: number;
  shadow_rate: number;
  blockers: BlockerBreakdown[];
  generated_at: string;
  data_quality_warnings: string[];
  demo_data: boolean;
};

export type WardCapacity = {
  ward_id: string;
  ward_name: string;
  specialty: string;
  bed_capacity: number;
  occupied: number;
  physical_vacant: number;
  effective_capacity: number;
  capacity_shadow: number;
  assignable_capacity: number;
  protected_reserve: number;
  occupancy_rate: number;
  effective_occupancy: number;
  staffed_bed_capacity: number;
  nurses_available: number;
  nurses_required: number;
  beds_per_nurse: number;
  oxygen_points_total: number;
  oxygen_points_free: number;
  monitors_total: number;
  monitors_free: number;
  acuity_weight: number;
  oxygen_capable: boolean;
  isolation_capable: boolean;
  blockers: BlockerBreakdown[];
};

export type BlockedBed = {
  bed_id: string;
  code: string;
  ward_id: string;
  ward_name: string;
  blocker: string;
  blocker_label: string;
  detail: string;
};

export type CapacityDetail = CapacitySummary & {
  wards: WardCapacity[];
  blocked_beds: BlockedBed[];
};

export type Horizon = {
  horizon_hours: number;
  expected_arrivals: number;
  expected_admissions: number;
  expected_releases: number;
  expected_usable_releases: number;
  projected_effective_capacity: number;
  projected_shortfall: number;
  hours_of_headroom: number;
  risk: "LOW" | "MODERATE" | "HIGH" | "CRITICAL";
};

export type ForecastPoint = {
  timestamp: string;
  arrivals: number;
  admissions: number;
  is_actual: boolean;
};

export type Forecast = {
  hospital_id: string;
  generated_at: string;
  surge_multiplier: number;
  horizons: Horizon[];
  series: ForecastPoint[];
  quality: {
    selected_model: string;
    baseline_mae: number;
    learned_mae: number | null;
    validation_hours: number;
    history_hours: number;
    quality: string;
    note: string;
  };
  releases_by_ward: Record<string, number>;
  demo_data: boolean;
};

export type Recommendation = {
  id: string;
  hospital_id: string;
  scenario: string;
  type: string;
  priority: number;
  action: string;
  target_ward_id: string | null;
  target_ward_name: string | null;
  expected_gain_beds: number;
  explanation: string;
  reason: Record<string, unknown> & {
    solver?: string;
    solver_status?: string;
    blocker?: string;
    blocker_label?: string;
    bed_ids?: string[];
    constraints_satisfied?: string[];
    binding_constraints?: string[];
    resources_consumed?: Record<string, number>;
    ward_state?: Record<string, number>;
  };
  confidence: string;
  status: "PENDING" | "APPROVED" | "REJECTED" | "SUPERSEDED";
  created_at: string;
};

export type Unactionable = {
  bed_id: string;
  ward_id: string;
  ward_name: string;
  blocker: string;
  blocker_label: string;
  detail: string;
  why_no_action: string;
};

export type OptimisationResult = {
  hospital_id: string;
  scenario: string;
  solver: string;
  solver_status: string;
  objective_value: number;
  current_effective_capacity: number;
  projected_effective_capacity: number;
  total_gain_beds: number;
  residual_shadow: number;
  recommendations: Recommendation[];
  unactionable: Unactionable[];
  binding_constraints: string[];
  generated_at: string;
};

export type DecisionResult = {
  recommendation: Recommendation;
  applied: boolean;
  capacity_before: number;
  capacity_after: number;
  audit_event_id: number;
  message: string;
};

export type TransferCandidate = {
  id: string;
  source_hospital_id: string;
  source_hospital_name: string;
  target_hospital_id: string;
  target_hospital_name: string;
  specialty: string;
  acuity_class: string;
  patients_under_review: number;
  distance_km: number;
  review_reason: string;
  constraints_satisfied: string[];
  decision_required_by: string;
};

export type WardAllocation = {
  ward_id: string;
  ward_name: string;
  specialty: string;
  assigned_critical: number;
  assigned_high: number;
  assigned_routine: number;
  capacity_used: number;
  capacity_available: number;
  protected_reserve: number;
};

export type SimulationResult = {
  hospital_id: string;
  event_type: string;
  surge_pct: number;
  surge_multiplier: number;
  horizon_hours: number;
  baseline: Horizon;
  surged: Horizon;
  demand_by_acuity: Record<string, number>;
  allocated_by_acuity: Record<string, number>;
  unallocated_by_acuity: Record<string, number>;
  allocations: WardAllocation[];
  protected_reserve_held: number;
  solver_status: string;
  reason: Record<string, unknown>;
  recommendations: Recommendation[];
  transfer_candidates: TransferCandidate[];
  narrative: string;
};

export type DistrictHospital = {
  hospital_id: string;
  hospital_name: string;
  facility_type: string;
  latitude: number;
  longitude: number;
  is_primary: boolean;
  total_beds: number;
  occupied: number;
  physical_vacant: number;
  effective_capacity: number;
  capacity_shadow: number;
  assignable_capacity: number;
  occupancy_rate: number;
  effective_occupancy: number;
  pressure: "NORMAL" | "ELEVATED" | "HIGH" | "CRITICAL";
  critical_capacity: number;
  isolation_capacity: number;
};

export type DistrictOverview = {
  district: string;
  hospitals: DistrictHospital[];
  total_beds: number;
  total_effective_capacity: number;
  total_capacity_shadow: number;
  transfer_candidates: TransferCandidate[];
  generated_at: string;
  demo_data: boolean;
};

export type AuditEvent = {
  id: number;
  hospital_id: string | null;
  actor: string;
  actor_role: string;
  action: string;
  entity_type: string;
  entity_id: string;
  before_state: Record<string, unknown> | null;
  after_state: Record<string, unknown> | null;
  timestamp: string;
};

export type User = {
  id: string;
  username: string;
  full_name: string;
  role: string;
  hospital_id: string | null;
  can_approve: boolean;
};

export type Bed = {
  id: string;
  code: string;
  ward_id: string;
  ward_name: string;
  state: string;
  blocker: string | null;
  blocker_label: string | null;
  detail: string | null;
  requires_oxygen: boolean;
  requires_monitor: boolean;
  isolation_capable: boolean;
  updated_at: string;
};

export type Resource = {
  id: string;
  type: string;
  ward_id: string | null;
  ward_name: string | null;
  total_qty: number;
  available_qty: number;
  unit: string;
  status: string;
};
