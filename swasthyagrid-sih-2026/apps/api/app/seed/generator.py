"""Deterministic synthetic data generator for DEMO_MODE.

Given the same seed, this produces the same district every time -- the demo must be
repeatable in front of judges. Randomness is confined to detail that does not move
the headline numbers (individual admission timestamps, hourly demand noise); ward
occupancy, rosters and resource counts come verbatim from `plan.py`.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import numpy as np
from passlib.context import CryptContext
from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.models import (
    Approval,
    AuditEvent,
    Bed,
    BedState,
    BedStateEvent,
    DemandHistory,
    Encounter,
    Hospital,
    Recommendation,
    Resource,
    Role,
    StaffCapacity,
    User,
    Ward,
)
from app.seed.plan import (
    ADMISSION_SHARE,
    DISTRICT,
    HospitalPlan,
    WardPlan,
    expected_daily_discharges,
    expected_hourly_arrivals,
)

SEED = 20260819
HISTORY_DAYS = 30

_pwd = CryptContext(schemes=["bcrypt"], deprecated="auto")

# Demo operators. Passwords are seeded here only because DEMO_MODE ships with
# synthetic data and no real patients; they are hashed, never stored in plain text.
DEMO_USERS = [
    ("u-admin", "msuper", "Dr. A. Ramaswamy (Medical Superintendent)", Role.ADMINISTRATOR),
    ("u-bedmgr", "bedmanager", "S. Kavitha (Bed Manager)", Role.BED_MANAGER),
    ("u-nurse", "nursinglead", "M. Latha (Nursing Superintendent)", Role.NURSING_LEAD),
    ("u-emerg", "emergency", "Dr. P. Suresh (Emergency Coordinator)", Role.EMERGENCY_COORDINATOR),
    ("u-district", "districtops", "R. Anbarasan (District Health Officer)", Role.DISTRICT_OPERATOR),
    ("u-viewer", "viewer", "Observer (Read Only)", Role.VIEWER),
]
DEMO_PASSWORD = "swasthya2026"

# Hour-of-day multiplier for emergency arrivals at an Indian district hospital:
# an OPD-driven late-morning peak and a larger evening peak.
_HOUR_PROFILE = np.array(
    [
        0.35,
        0.28,
        0.24,
        0.22,
        0.26,
        0.40,
        0.62,
        0.85,
        1.15,
        1.45,
        1.60,
        1.55,
        1.35,
        1.15,
        1.05,
        1.05,
        1.20,
        1.45,
        1.65,
        1.55,
        1.25,
        0.95,
        0.70,
        0.48,
    ]
)
# Monday .. Sunday. Mondays absorb weekend deferral.
_WEEKDAY_PROFILE = np.array([1.18, 1.05, 1.00, 0.98, 1.02, 0.92, 0.85])
# Discharges cluster around the consultant round and afternoon paperwork.
_DISCHARGE_PROFILE = np.array(
    [
        0.02,
        0.01,
        0.01,
        0.01,
        0.01,
        0.02,
        0.05,
        0.12,
        0.35,
        0.85,
        1.55,
        1.80,
        1.60,
        1.35,
        1.10,
        0.80,
        0.55,
        0.35,
        0.22,
        0.15,
        0.10,
        0.06,
        0.04,
        0.03,
    ]
)


def _floor_hour(dt: datetime) -> datetime:
    return dt.replace(minute=0, second=0, microsecond=0)


def _bed_rows(ward: WardPlan, now: datetime) -> list[Bed]:
    """Materialise a ward's beds in a fixed, documented order.

    Bed 1..occupied are OCCUPIED; the remaining physically-vacant beds carry the
    ward's recorded maintenance / cleaning / hold / isolation-reserve states, and
    everything left over is AVAILABLE. Whether an AVAILABLE bed is *usable* is not
    decided here -- that is the capacity engine's job.
    """
    beds: list[Bed] = []
    states: list[tuple[BedState, bool, str | None]] = []
    states += [(BedState.OCCUPIED, False, None)] * ward.occupied
    states += [(BedState.MAINTENANCE, True, "Engineering ticket raised")] * ward.maintenance
    states += [(BedState.CLEANING, False, None)] * ward.cleaning
    states += [(BedState.RESERVED, False, "Administrative hold")] * ward.admin_hold
    states += [
        (BedState.ISOLATION_RESERVED, False, "Infection-control reserve")
    ] * ward.isolation_reserved
    remaining = ward.capacity - len(states)
    if remaining < 0:
        raise ValueError(f"{ward.id}: bed states ({len(states)}) exceed capacity {ward.capacity}")
    states += [(BedState.AVAILABLE, False, None)] * remaining

    for idx, (state, maint, hold) in enumerate(states, start=1):
        beds.append(
            Bed(
                id=f"{ward.id}-B{idx:03d}",
                ward_id=ward.id,
                code=f"B{idx:03d}",
                state=state,
                oxygen_capable=ward.oxygen_capable,
                isolation_capable=ward.isolation_capable,
                requires_oxygen=ward.requires_oxygen,
                requires_monitor=ward.requires_monitor,
                specialty_tags=ward.specialty,
                maintenance_flag=maint,
                hold_reason=hold,
                updated_at=now,
            )
        )
    return beds


def _encounter_rows(
    ward: WardPlan, beds: list[Bed], now: datetime, rng: np.random.Generator
) -> list[Encounter]:
    """One non-identifying encounter per occupied bed, with an expected discharge time.

    Elapsed stay is drawn uniformly across the expected length of stay, which is what
    produces a realistic spread of upcoming discharges for the release forecast.
    """
    occupied = [b for b in beds if b.state == BedState.OCCUPIED]
    rows: list[Encounter] = []
    for idx, bed in enumerate(occupied, start=1):
        total_los = max(6.0, float(rng.normal(ward.los_hours, ward.los_hours * 0.35)))
        elapsed = float(rng.uniform(0.0, total_los))
        admission = now - timedelta(hours=elapsed)
        acuity = (
            "CRITICAL"
            if ward.acuity_weight >= 5
            else ("HIGH" if ward.acuity_weight >= 3 else "ROUTINE")
        )
        rows.append(
            Encounter(
                id=f"{ward.id}-E{idx:03d}",
                ward_id=ward.id,
                bed_id=bed.id,
                acuity_class=acuity,
                specialty=ward.specialty,
                admission_time=admission,
                expected_discharge_time=admission + timedelta(hours=total_los),
                oxygen_required=ward.requires_oxygen,
                monitor_required=ward.requires_monitor,
                isolation_required=ward.isolation_capable,
            )
        )
    return rows


def _resource_rows(hp: HospitalPlan) -> list[Resource]:
    """Ward-level installed resources plus the hospital's spare pools.

    `available_qty` is the *recorded* free count. The capacity engine recomputes it
    from occupancy and the API surfaces any disagreement as a data-quality warning,
    so there is a single source of truth on screen.
    """
    rows: list[Resource] = []
    for w in hp.wards:
        if w.oxygen_points:
            rows.append(
                Resource(
                    id=f"{w.id}-OXY",
                    hospital_id=hp.id,
                    ward_id=w.id,
                    type="OXYGEN_POINT",
                    total_qty=w.oxygen_points,
                    available_qty=max(0, w.oxygen_points - w.occupied),
                    unit="point",
                )
            )
        if w.monitors:
            rows.append(
                Resource(
                    id=f"{w.id}-MON",
                    hospital_id=hp.id,
                    ward_id=w.id,
                    type="MONITOR",
                    total_qty=w.monitors,
                    available_qty=max(0, w.monitors - w.occupied),
                    unit="unit",
                )
            )
    # Hospital-level spare pools -- the optimiser's levers.
    pools = [
        ("CLEANING_TEAM", hp.cleaning_teams, hp.cleaning_teams, "team"),
        ("FLOAT_NURSE", hp.float_nurses, hp.float_nurses, "nurse"),
        ("OXYGEN_POINT_SPARE", hp.spare_oxygen_points, hp.spare_oxygen_points, "point"),
        ("MONITOR_SPARE", hp.spare_monitors, hp.spare_monitors, "unit"),
        ("VENTILATOR", hp.ventilators_total, hp.ventilators_available, "unit"),
    ]
    for rtype, total, avail, unit in pools:
        if total:
            rows.append(
                Resource(
                    id=f"{hp.id}-{rtype}",
                    hospital_id=hp.id,
                    ward_id=None,
                    type=rtype,
                    total_qty=total,
                    available_qty=avail,
                    unit=unit,
                )
            )
    return rows


def _staff_rows(hp: HospitalPlan) -> list[StaffCapacity]:
    rows: list[StaffCapacity] = []
    for w in hp.wards:
        rows.append(
            StaffCapacity(
                id=f"{w.id}-NURSE",
                ward_id=w.id,
                role="STAFF_NURSE",
                shift="CURRENT",
                required_count=w.nurses_required,
                available_count=w.nurses_available,
                skill_tags=w.specialty,
            )
        )
    return rows


def _demand_rows(hp: HospitalPlan, now: datetime, rng: np.random.Generator) -> list[DemandHistory]:
    """HISTORY_DAYS of hourly arrivals/admissions/discharges with a stable profile."""
    rows: list[DemandHistory] = []
    start = _floor_hour(now) - timedelta(days=HISTORY_DAYS)
    hours = HISTORY_DAYS * 24

    arrivals_base = expected_hourly_arrivals(hp)
    # Normalise the discharge profile so the day's discharges sum to the rate
    # implied by occupancy and length of stay, keeping admissions and discharges
    # in balance at a stable occupancy.
    discharge_scale = expected_daily_discharges(hp) / float(_DISCHARGE_PROFILE.sum())

    for h in range(hours):
        ts = start + timedelta(hours=h)
        hour_f = _HOUR_PROFILE[ts.hour]
        day_f = _WEEKDAY_PROFILE[ts.weekday()]
        # Gentle seasonal drift so the forecast has a trend to pick up.
        drift = 1.0 + 0.10 * np.sin(2 * np.pi * h / (24 * 14))
        arrivals = max(0, int(rng.poisson(arrivals_base * hour_f * day_f * drift)))
        admissions = max(0, int(rng.binomial(arrivals, ADMISSION_SHARE))) if arrivals else 0
        discharge_rate = discharge_scale * _DISCHARGE_PROFILE[ts.hour] * day_f
        discharges = max(0, int(rng.poisson(max(0.01, discharge_rate))))
        rows.append(
            DemandHistory(
                hospital_id=hp.id,
                timestamp=ts,
                arrivals=arrivals,
                admissions=admissions,
                discharges=discharges,
            )
        )
    return rows


def _bed_event_rows(beds: list[Bed], now: datetime) -> list[BedStateEvent]:
    """A short, plausible state-change trail for the beds that are currently blocked."""
    events: list[BedStateEvent] = []
    for bed in beds:
        if bed.state in (BedState.CLEANING, BedState.MAINTENANCE):
            reason = (
                "Discharge completed, terminal cleaning pending"
                if bed.state == BedState.CLEANING
                else "Bed frame / oxygen outlet fault reported"
            )
            events.append(
                BedStateEvent(
                    bed_id=bed.id,
                    previous_state=BedState.OCCUPIED.value,
                    new_state=bed.state.value,
                    reason=reason,
                    actor_type="WARD_STAFF",
                    timestamp=now - timedelta(hours=2),
                )
            )
    return events


def clear_operational_data(db: Session) -> None:
    """Drop everything a reseed regenerates. Ordered to respect foreign keys."""
    for model in (
        Approval,
        AuditEvent,
        Recommendation,
        BedStateEvent,
        Encounter,
        DemandHistory,
        Resource,
        StaffCapacity,
        Bed,
        Ward,
        Hospital,
        User,
    ):
        db.execute(delete(model))
    db.flush()


def seed_district(db: Session, now: datetime | None = None) -> dict[str, int]:
    """Populate the whole district. Idempotent: clears first, then rebuilds."""
    now = _floor_hour(now or datetime.now(UTC))
    rng = np.random.default_rng(SEED)

    clear_operational_data(db)

    counts = {"hospitals": 0, "wards": 0, "beds": 0, "encounters": 0, "demand_rows": 0}

    for hp in DISTRICT:
        db.add(
            Hospital(
                id=hp.id,
                name=hp.name,
                district=hp.district,
                facility_type=hp.facility_type,
                latitude=hp.latitude,
                longitude=hp.longitude,
                is_primary=hp.is_primary,
                active=True,
            )
        )
        counts["hospitals"] += 1
        db.flush()

        for wp in hp.wards:
            db.add(
                Ward(
                    id=wp.id,
                    hospital_id=hp.id,
                    name=wp.name,
                    specialty=wp.specialty,
                    bed_capacity=wp.capacity,
                    oxygen_capable=wp.oxygen_capable,
                    isolation_capable=wp.isolation_capable,
                    beds_per_nurse=wp.beds_per_nurse,
                    protected_reserve=wp.protected_reserve,
                    acuity_weight=wp.acuity_weight,
                    status="ACTIVE",
                )
            )
            counts["wards"] += 1
            db.flush()

            beds = _bed_rows(wp, now)
            db.add_all(beds)
            counts["beds"] += len(beds)
            # Flush before anything that references a bed: encounters and state
            # events carry plain FK strings, so we insert the parents explicitly
            # rather than relying on unit-of-work ordering.
            db.flush()

            encounters = _encounter_rows(wp, beds, now, rng)
            db.add_all(encounters)
            counts["encounters"] += len(encounters)

            db.add_all(_bed_event_rows(beds, now))

        db.add_all(_resource_rows(hp))
        db.add_all(_staff_rows(hp))
        demand = _demand_rows(hp, now, rng)
        db.add_all(demand)
        counts["demand_rows"] += len(demand)

    for uid, username, full_name, role in DEMO_USERS:
        db.add(
            User(
                id=uid,
                username=username,
                full_name=full_name,
                password_hash=_pwd.hash(DEMO_PASSWORD),
                role=role,
                hospital_id=DISTRICT[0].id,
                active=True,
            )
        )

    db.flush()
    return counts
