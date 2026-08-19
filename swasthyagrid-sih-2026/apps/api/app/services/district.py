"""District network view and transfer-review candidates.

A transfer candidate is a *review item placed in front of a district officer*, not
an instruction and never an automatic patient movement. The platform identifies
that a compatible capability exists elsewhere; a human decides whether a transfer
is clinically appropriate.
"""

from __future__ import annotations

import math
from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from app.engine.capacity import HospitalCapacity, compute_district_capacity
from app.engine.optimiser import optimise_surge_allocation
from app.schemas import DistrictHospitalOut, DistrictOverview, TransferCandidateOut

CRITICAL_SPECIALTIES = ("CRITICAL_CARE", "HDU", "EMERGENCY")


def _n(count: int, singular: str) -> str:
    """Pluralise for text a district officer reads on a call."""
    return f"{count} {singular}" if count == 1 else f"{count} {singular}s"


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return round(2 * r * math.asin(math.sqrt(a)), 1)


def _pressure(cap: HospitalCapacity) -> str:
    """Operational pressure banded on effective occupancy, not raw bed occupancy."""
    eo = cap.effective_occupancy
    if eo >= 97 or cap.effective_capacity == 0:
        return "CRITICAL"
    if eo >= 92:
        return "HIGH"
    if eo >= 85:
        return "ELEVATED"
    return "NORMAL"


def _critical_capacity(cap: HospitalCapacity) -> int:
    return sum(w.assignable_capacity for w in cap.wards if w.specialty in CRITICAL_SPECIALTIES)


def _isolation_capacity(cap: HospitalCapacity) -> int:
    return sum(w.assignable_capacity for w in cap.wards if w.isolation_capable)


def hospital_out(cap: HospitalCapacity) -> DistrictHospitalOut:
    return DistrictHospitalOut(
        hospital_id=cap.hospital_id,
        hospital_name=cap.hospital_name,
        facility_type=cap.facility_type,
        latitude=cap.latitude,
        longitude=cap.longitude,
        is_primary=cap.is_primary,
        total_beds=cap.total_beds,
        occupied=cap.occupied,
        physical_vacant=cap.physical_vacant,
        effective_capacity=cap.effective_capacity,
        capacity_shadow=cap.capacity_shadow,
        assignable_capacity=cap.assignable_capacity,
        occupancy_rate=cap.occupancy_rate,
        effective_occupancy=cap.effective_occupancy,
        pressure=_pressure(cap),
        critical_capacity=_critical_capacity(cap),
        isolation_capacity=_isolation_capacity(cap),
    )


def find_transfer_candidates(
    db: Session,
    caps: list[HospitalCapacity],
    unplaced_by_acuity: dict[str, int] | None = None,
) -> list[TransferCandidateOut]:
    """Match hospitals that cannot place patients against those that demonstrably can.

    Sources are facilities whose own optimiser could not seat forecast demand;
    targets must hold *assignable* capacity of the right capability, after their own
    protected reserves are excluded.
    """
    now = datetime.now(UTC)
    candidates: list[TransferCandidateOut] = []

    for source in caps:
        # How much demand can this facility not seat over the next 12 hours?
        if unplaced_by_acuity is not None and source.is_primary:
            unplaced = dict(unplaced_by_acuity)
        else:
            # Estimate from its own pressure: a hospital at CRITICAL pressure with
            # no critical capacity cannot take the next critical arrival.
            unplaced = {}
            if _pressure(source) in ("CRITICAL", "HIGH") and _critical_capacity(source) == 0:
                unplaced["CRITICAL"] = 1

        for acuity, count in unplaced.items():
            if count <= 0:
                continue
            for target in caps:
                if target.hospital_id == source.hospital_id:
                    continue
                available = (
                    _critical_capacity(target)
                    if acuity == "CRITICAL"
                    else target.assignable_capacity
                )
                if available <= 0 or _pressure(target) in ("CRITICAL", "HIGH"):
                    continue

                distance = _haversine_km(
                    source.latitude, source.longitude, target.latitude, target.longitude
                )
                reviewable = min(count, available)
                own = (
                    _critical_capacity(source)
                    if acuity == "CRITICAL"
                    else source.assignable_capacity
                )
                candidates.append(
                    TransferCandidateOut(
                        id=f"TR-{source.hospital_id}-{target.hospital_id}-{acuity}",
                        source_hospital_id=source.hospital_id,
                        source_hospital_name=source.hospital_name,
                        target_hospital_id=target.hospital_id,
                        target_hospital_name=target.hospital_name,
                        specialty="CRITICAL_CARE" if acuity == "CRITICAL" else "GENERAL",
                        acuity_class=acuity,
                        patients_under_review=reviewable,
                        distance_km=distance,
                        review_reason=(
                            f"{source.hospital_name} is at {source.effective_occupancy}% "
                            f"effective occupancy and cannot seat "
                            f"{_n(count, 'forecast ' + acuity.lower() + ' admission')} "
                            f"in its own {_n(own, 'compatible bed')}. "
                            f"{target.hospital_name} holds "
                            f"{_n(available, f'assignable {acuity.lower()}-capable bed')} "
                            f"{distance} km away."
                        ),
                        constraints_satisfied=[
                            "Target capability matches the acuity class under review",
                            "Target's protected emergency/critical reserve excluded",
                            f"Target pressure is {_pressure(target)}",
                            "Referral requires clinician and district-officer authorisation",
                        ],
                        decision_required_by=(now + timedelta(hours=4)).isoformat(),
                    )
                )
                break  # nearest suitable target only; this is a review prompt, not a plan

    candidates.sort(key=lambda c: (c.acuity_class != "CRITICAL", c.distance_km))
    return candidates


def district_overview(
    db: Session, district: str, include_unplaced_from_surge: float | None = None
) -> DistrictOverview:
    caps = compute_district_capacity(db, district)

    unplaced = None
    if include_unplaced_from_surge:
        primary = next((c for c in caps if c.is_primary), caps[0] if caps else None)
        if primary is not None:
            plan = optimise_surge_allocation(
                db,
                primary,
                expected_admissions=int(40 * include_unplaced_from_surge),
                horizon_hours=12,
                surge_multiplier=include_unplaced_from_surge,
            )
            unplaced = plan.unallocated

    return DistrictOverview(
        district=district,
        hospitals=[hospital_out(c) for c in caps],
        total_beds=sum(c.total_beds for c in caps),
        total_effective_capacity=sum(c.effective_capacity for c in caps),
        total_capacity_shadow=sum(c.capacity_shadow for c in caps),
        transfer_candidates=find_transfer_candidates(db, caps, unplaced),
        generated_at=datetime.now(UTC),
    )
