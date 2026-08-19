"""Effective Capacity Engine and Capacity Shadow decomposition.

The product thesis in one function: a physically empty bed is not usable capacity
until every mandatory operational constraint for its next admission is satisfied.

    physical_vacant  = beds not currently occupied
    effective        = vacant beds that could accept an admission right now
    capacity_shadow  = physical_vacant - effective

Every shadow bed is attributed to exactly one blocker, so the breakdown always
reconciles to the shadow total. That reconciliation is an invariant, asserted in
`tests/test_capacity_engine.py`, not a presentation detail.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Bed, BedState, BlockerType, Hospital, Resource, StaffCapacity, Ward

# Blockers are applied in this order and a bed is charged to the *first* one that
# stops it. Recorded bed states come first because they are ground truth from the
# ward; derived capability shortfalls follow. The order also encodes operational
# reality: no point allocating a nurse to a bed that is still being disinfected.
BLOCKER_PRECEDENCE = [
    BlockerType.MAINTENANCE,
    BlockerType.CLEANING,
    BlockerType.ADMIN_HOLD,
    BlockerType.ISOLATION_RESERVE,
    BlockerType.STAFFING,
    BlockerType.OXYGEN,
    BlockerType.EQUIPMENT,
]

BLOCKER_LABELS = {
    BlockerType.MAINTENANCE: "Maintenance / engineering",
    BlockerType.CLEANING: "Cleaning & disinfection pending",
    BlockerType.ADMIN_HOLD: "Administrative hold",
    BlockerType.ISOLATION_RESERVE: "Infection-control reserve",
    BlockerType.STAFFING: "Nursing capacity unavailable",
    BlockerType.OXYGEN: "Oxygen point unavailable",
    BlockerType.EQUIPMENT: "Monitor / equipment unavailable",
}

# Whether a blocker can plausibly be cleared inside the operational action window
# by reallocating a hospital-level spare pool. Maintenance cannot.
BLOCKER_ACTIONABLE = {
    BlockerType.MAINTENANCE: False,
    BlockerType.CLEANING: True,
    BlockerType.ADMIN_HOLD: True,
    BlockerType.ISOLATION_RESERVE: False,
    BlockerType.STAFFING: True,
    BlockerType.OXYGEN: True,
    BlockerType.EQUIPMENT: True,
}


@dataclass
class BlockedBed:
    bed_id: str
    code: str
    ward_id: str
    ward_name: str
    blocker: BlockerType
    detail: str


@dataclass
class WardCapacity:
    ward_id: str
    ward_name: str
    specialty: str
    bed_capacity: int
    occupied: int
    physical_vacant: int
    effective_capacity: int
    capacity_shadow: int
    blockers: dict[BlockerType, int]
    blocked_beds: list[BlockedBed]
    staffed_bed_capacity: int
    nurses_available: int
    nurses_required: int
    beds_per_nurse: int
    oxygen_points_total: int
    oxygen_points_free: int
    monitors_total: int
    monitors_free: int
    protected_reserve: int
    acuity_weight: int
    oxygen_capable: bool
    isolation_capable: bool

    @property
    def occupancy_rate(self) -> float:
        return round(100.0 * self.occupied / self.bed_capacity, 1) if self.bed_capacity else 0.0

    @property
    def effective_occupancy(self) -> float:
        """Occupancy measured against usable capacity rather than the bed count.

        This is the number that reflects what the ward can actually absorb.
        """
        denom = self.occupied + self.effective_capacity
        return round(100.0 * self.occupied / denom, 1) if denom else 100.0

    @property
    def assignable_capacity(self) -> int:
        """Effective capacity the optimiser may allocate, after protecting reserves."""
        return max(0, self.effective_capacity - self.protected_reserve)


@dataclass
class HospitalCapacity:
    hospital_id: str
    hospital_name: str
    district: str
    facility_type: str
    is_primary: bool
    latitude: float
    longitude: float
    total_beds: int
    occupied: int
    physical_vacant: int
    effective_capacity: int
    capacity_shadow: int
    blockers: dict[BlockerType, int]
    wards: list[WardCapacity]
    generated_at: datetime
    data_quality_warnings: list[str] = field(default_factory=list)

    @property
    def occupancy_rate(self) -> float:
        return round(100.0 * self.occupied / self.total_beds, 1) if self.total_beds else 0.0

    @property
    def effective_occupancy(self) -> float:
        denom = self.occupied + self.effective_capacity
        return round(100.0 * self.occupied / denom, 1) if denom else 100.0

    @property
    def shadow_rate(self) -> float:
        """Share of physically vacant beds that are not actually usable."""
        return (
            round(100.0 * self.capacity_shadow / self.physical_vacant, 1)
            if self.physical_vacant
            else 0.0
        )

    @property
    def blocked_beds(self) -> list[BlockedBed]:
        return [b for w in self.wards for b in w.blocked_beds]

    @property
    def assignable_capacity(self) -> int:
        return sum(w.assignable_capacity for w in self.wards)


def _empty_blockers() -> dict[BlockerType, int]:
    return {b: 0 for b in BLOCKER_PRECEDENCE}


def compute_ward_capacity(
    ward: Ward,
    beds: list[Bed],
    nurses_available: int,
    nurses_required: int,
    oxygen_points_total: int,
    monitors_total: int,
) -> WardCapacity:
    """Derive usable capacity for one ward from its raw operational state."""
    beds = sorted(beds, key=lambda b: b.code)
    occupied_beds = [b for b in beds if b.state == BedState.OCCUPIED]
    occupied = len(occupied_beds)
    vacant = [b for b in beds if b.state != BedState.OCCUPIED]

    blockers = _empty_blockers()
    blocked: list[BlockedBed] = []

    def charge(bed: Bed, blocker: BlockerType, detail: str) -> None:
        blockers[blocker] += 1
        blocked.append(
            BlockedBed(
                bed_id=bed.id,
                code=bed.code,
                ward_id=ward.id,
                ward_name=ward.name,
                blocker=blocker,
                detail=detail,
            )
        )

    # -- Stage 1: states recorded by ward staff -----------------------------
    candidates: list[Bed] = []
    for bed in vacant:
        if bed.state == BedState.MAINTENANCE or bed.maintenance_flag:
            charge(bed, BlockerType.MAINTENANCE, bed.hold_reason or "Out of service for repair")
        elif bed.state == BedState.CLEANING:
            charge(bed, BlockerType.CLEANING, "Terminal cleaning / disinfection pending")
        elif bed.state == BedState.RESERVED:
            charge(bed, BlockerType.ADMIN_HOLD, bed.hold_reason or "Held by administration")
        elif bed.state == BedState.ISOLATION_RESERVED:
            charge(
                bed,
                BlockerType.ISOLATION_RESERVE,
                bed.hold_reason or "Reserved for infection-control cohorting",
            )
        else:
            candidates.append(bed)

    # -- Stage 2: nursing capacity ------------------------------------------
    # A ward can only safely staff `available nurses x sanctioned ratio` beds, never
    # more than it physically has. Occupied beds consume that allowance first.
    staffed_bed_capacity = min(ward.bed_capacity, nurses_available * ward.beds_per_nurse)
    staff_slots = max(0, staffed_bed_capacity - occupied)
    if len(candidates) > staff_slots:
        shortfall = len(candidates) - staff_slots
        # Release the lowest-numbered beds first; block the tail. Deterministic so
        # the same bed is named in the recommendation every run.
        for bed in candidates[len(candidates) - shortfall :]:
            charge(
                bed,
                BlockerType.STAFFING,
                f"Ward is staffed for {staffed_bed_capacity} of {ward.bed_capacity} beds "
                f"({nurses_available}/{nurses_required} nurses on shift "
                f"at 1:{ward.beds_per_nurse})",
            )
        candidates = candidates[: len(candidates) - shortfall]

    # -- Stage 3: oxygen points ---------------------------------------------
    oxygen_in_use = sum(1 for b in occupied_beds if b.requires_oxygen)
    oxygen_free = max(0, oxygen_points_total - oxygen_in_use)
    needs_oxygen = [b for b in candidates if b.requires_oxygen]
    if len(needs_oxygen) > oxygen_free:
        excess = needs_oxygen[oxygen_free:]
        for bed in excess:
            charge(
                bed,
                BlockerType.OXYGEN,
                f"{oxygen_free} of {oxygen_points_total} oxygen points free; "
                f"{oxygen_in_use} in use by current patients",
            )
        blocked_ids = {b.id for b in excess}
        candidates = [b for b in candidates if b.id not in blocked_ids]

    # -- Stage 4: monitors / equipment ---------------------------------------
    monitors_in_use = sum(1 for b in occupied_beds if b.requires_monitor)
    monitors_free = max(0, monitors_total - monitors_in_use)
    needs_monitor = [b for b in candidates if b.requires_monitor]
    if len(needs_monitor) > monitors_free:
        excess = needs_monitor[monitors_free:]
        for bed in excess:
            charge(
                bed,
                BlockerType.EQUIPMENT,
                f"{monitors_free} of {monitors_total} cardiac monitors free; "
                f"{monitors_in_use} in use by current patients",
            )
        blocked_ids = {b.id for b in excess}
        candidates = [b for b in candidates if b.id not in blocked_ids]

    effective = len(candidates)
    physical_vacant = len(vacant)
    shadow = physical_vacant - effective
    assert shadow == sum(blockers.values()), f"{ward.id}: blocker decomposition does not reconcile"

    return WardCapacity(
        ward_id=ward.id,
        ward_name=ward.name,
        specialty=ward.specialty,
        bed_capacity=ward.bed_capacity,
        occupied=occupied,
        physical_vacant=physical_vacant,
        effective_capacity=effective,
        capacity_shadow=shadow,
        blockers=blockers,
        blocked_beds=blocked,
        staffed_bed_capacity=staffed_bed_capacity,
        nurses_available=nurses_available,
        nurses_required=nurses_required,
        beds_per_nurse=ward.beds_per_nurse,
        oxygen_points_total=oxygen_points_total,
        oxygen_points_free=oxygen_free,
        monitors_total=monitors_total,
        monitors_free=monitors_free,
        protected_reserve=ward.protected_reserve,
        acuity_weight=ward.acuity_weight,
        oxygen_capable=ward.oxygen_capable,
        isolation_capable=ward.isolation_capable,
    )


def compute_hospital_capacity(db: Session, hospital_id: str) -> HospitalCapacity:
    """Load one hospital's state and derive its full capacity picture."""
    hospital = db.get(Hospital, hospital_id)
    if hospital is None:
        raise LookupError(f"Unknown hospital: {hospital_id}")

    wards = list(db.scalars(select(Ward).where(Ward.hospital_id == hospital_id).order_by(Ward.id)))
    ward_ids = [w.id for w in wards]

    beds_by_ward: dict[str, list[Bed]] = {wid: [] for wid in ward_ids}
    for bed in db.scalars(select(Bed).where(Bed.ward_id.in_(ward_ids))):
        beds_by_ward[bed.ward_id].append(bed)

    staff_by_ward: dict[str, StaffCapacity] = {}
    for s in db.scalars(select(StaffCapacity).where(StaffCapacity.ward_id.in_(ward_ids))):
        if s.role == "STAFF_NURSE":
            staff_by_ward[s.ward_id] = s

    resources = list(db.scalars(select(Resource).where(Resource.hospital_id == hospital_id)))
    oxygen_by_ward = {r.ward_id: r for r in resources if r.type == "OXYGEN_POINT" and r.ward_id}
    monitors_by_ward = {r.ward_id: r for r in resources if r.type == "MONITOR" and r.ward_id}

    ward_caps: list[WardCapacity] = []
    warnings: list[str] = []
    for ward in wards:
        staff = staff_by_ward.get(ward.id)
        oxygen = oxygen_by_ward.get(ward.id)
        monitor = monitors_by_ward.get(ward.id)
        wc = compute_ward_capacity(
            ward=ward,
            beds=beds_by_ward.get(ward.id, []),
            nurses_available=staff.available_count if staff else 0,
            nurses_required=staff.required_count if staff else 0,
            oxygen_points_total=oxygen.total_qty if oxygen else 0,
            monitors_total=monitor.total_qty if monitor else 0,
        )
        ward_caps.append(wc)

        # Data quality: the ward's recorded free count should match what occupancy implies.
        if oxygen and oxygen.available_qty != wc.oxygen_points_free:
            warnings.append(
                f"{ward.name}: recorded free oxygen points ({oxygen.available_qty}) "
                f"differs from occupancy-derived value ({wc.oxygen_points_free})"
            )
        if monitor and monitor.available_qty != wc.monitors_free:
            warnings.append(
                f"{ward.name}: recorded free monitors ({monitor.available_qty}) "
                f"differs from occupancy-derived value ({wc.monitors_free})"
            )

    totals = _empty_blockers()
    for wc in ward_caps:
        for blocker, count in wc.blockers.items():
            totals[blocker] += count

    return HospitalCapacity(
        hospital_id=hospital.id,
        hospital_name=hospital.name,
        district=hospital.district,
        facility_type=hospital.facility_type,
        is_primary=hospital.is_primary,
        latitude=hospital.latitude,
        longitude=hospital.longitude,
        total_beds=sum(w.bed_capacity for w in ward_caps),
        occupied=sum(w.occupied for w in ward_caps),
        physical_vacant=sum(w.physical_vacant for w in ward_caps),
        effective_capacity=sum(w.effective_capacity for w in ward_caps),
        capacity_shadow=sum(w.capacity_shadow for w in ward_caps),
        blockers=totals,
        wards=ward_caps,
        generated_at=datetime.now(UTC),
        data_quality_warnings=warnings,
    )


def compute_district_capacity(db: Session, district: str) -> list[HospitalCapacity]:
    hospitals = list(
        db.scalars(
            select(Hospital)
            .where(Hospital.district == district, Hospital.active.is_(True))
            .order_by(Hospital.is_primary.desc(), Hospital.id)
        )
    )
    return [compute_hospital_capacity(db, h.id) for h in hospitals]
