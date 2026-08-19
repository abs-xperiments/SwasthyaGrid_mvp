"""Translate engine dataclasses into API response models."""

from __future__ import annotations

from app.engine.capacity import (
    BLOCKER_ACTIONABLE,
    BLOCKER_LABELS,
    BLOCKER_PRECEDENCE,
    HospitalCapacity,
    WardCapacity,
)
from app.engine.forecast import ForecastResult
from app.models import BlockerType, Recommendation
from app.schemas import (
    BlockedBedOut,
    BlockerBreakdown,
    CapacityDetail,
    CapacitySummary,
    ForecastOut,
    ForecastPoint,
    ForecastQualityOut,
    HorizonOut,
    RecommendationOut,
    WardCapacityOut,
)


def blockers_out(counts: dict[BlockerType, int]) -> list[BlockerBreakdown]:
    """Always emit the full taxonomy in a fixed order, including zeros.

    A blocker that is absent today is still part of the model; hiding it would make
    the breakdown look different every time the data changes.
    """
    return [
        BlockerBreakdown(
            blocker=b.value,
            label=BLOCKER_LABELS[b],
            count=counts.get(b, 0),
            actionable=BLOCKER_ACTIONABLE[b],
        )
        for b in BLOCKER_PRECEDENCE
    ]


def ward_out(w: WardCapacity) -> WardCapacityOut:
    return WardCapacityOut(
        ward_id=w.ward_id,
        ward_name=w.ward_name,
        specialty=w.specialty,
        bed_capacity=w.bed_capacity,
        occupied=w.occupied,
        physical_vacant=w.physical_vacant,
        effective_capacity=w.effective_capacity,
        capacity_shadow=w.capacity_shadow,
        assignable_capacity=w.assignable_capacity,
        protected_reserve=w.protected_reserve,
        occupancy_rate=w.occupancy_rate,
        effective_occupancy=w.effective_occupancy,
        staffed_bed_capacity=w.staffed_bed_capacity,
        nurses_available=w.nurses_available,
        nurses_required=w.nurses_required,
        beds_per_nurse=w.beds_per_nurse,
        oxygen_points_total=w.oxygen_points_total,
        oxygen_points_free=w.oxygen_points_free,
        monitors_total=w.monitors_total,
        monitors_free=w.monitors_free,
        acuity_weight=w.acuity_weight,
        oxygen_capable=w.oxygen_capable,
        isolation_capable=w.isolation_capable,
        blockers=blockers_out(w.blockers),
    )


def summary_out(cap: HospitalCapacity) -> CapacitySummary:
    return CapacitySummary(
        hospital_id=cap.hospital_id,
        hospital_name=cap.hospital_name,
        district=cap.district,
        facility_type=cap.facility_type,
        is_primary=cap.is_primary,
        total_beds=cap.total_beds,
        occupied=cap.occupied,
        physical_vacant=cap.physical_vacant,
        effective_capacity=cap.effective_capacity,
        capacity_shadow=cap.capacity_shadow,
        assignable_capacity=cap.assignable_capacity,
        occupancy_rate=cap.occupancy_rate,
        effective_occupancy=cap.effective_occupancy,
        shadow_rate=cap.shadow_rate,
        blockers=blockers_out(cap.blockers),
        generated_at=cap.generated_at,
        data_quality_warnings=cap.data_quality_warnings,
    )


def detail_out(cap: HospitalCapacity) -> CapacityDetail:
    return CapacityDetail(
        **summary_out(cap).model_dump(),
        wards=[ward_out(w) for w in cap.wards],
        blocked_beds=[
            BlockedBedOut(
                bed_id=b.bed_id,
                code=b.code,
                ward_id=b.ward_id,
                ward_name=b.ward_name,
                blocker=b.blocker.value,
                blocker_label=BLOCKER_LABELS[b.blocker],
                detail=b.detail,
            )
            for b in cap.blocked_beds
        ],
    )


def horizon_out(h) -> HorizonOut:
    return HorizonOut(
        horizon_hours=h.horizon_hours,
        expected_arrivals=h.expected_arrivals,
        expected_admissions=h.expected_admissions,
        expected_releases=h.expected_releases,
        expected_usable_releases=h.expected_usable_releases,
        projected_effective_capacity=h.projected_effective_capacity,
        projected_shortfall=h.projected_shortfall,
        hours_of_headroom=h.hours_of_headroom,
        risk=h.risk,
    )


def forecast_out(f: ForecastResult) -> ForecastOut:
    series = [
        ForecastPoint(
            timestamp=p.timestamp,
            arrivals=p.arrivals,
            admissions=p.admissions,
            is_actual=p.is_actual,
        )
        for p in [*f.history, *f.projection]
    ]
    return ForecastOut(
        hospital_id=f.hospital_id,
        generated_at=f.generated_at,
        surge_multiplier=f.surge_multiplier,
        horizons=[horizon_out(h) for h in f.horizons],
        series=series,
        quality=ForecastQualityOut(
            selected_model=f.quality.selected_model,
            baseline_mae=f.quality.baseline_mae,
            learned_mae=f.quality.learned_mae,
            validation_hours=f.quality.validation_hours,
            history_hours=f.quality.history_hours,
            quality=f.quality.quality,
            note=f.quality.note,
        ),
        releases_by_ward=f.releases_by_ward,
    )


def recommendation_out(rec: Recommendation, ward_names: dict[str, str]) -> RecommendationOut:
    return RecommendationOut(
        id=rec.id,
        hospital_id=rec.hospital_id,
        scenario=rec.scenario,
        type=rec.type,
        priority=rec.priority,
        action=rec.action,
        target_ward_id=rec.target_ward_id,
        target_ward_name=ward_names.get(rec.target_ward_id or "", None),
        expected_gain_beds=rec.expected_gain_beds,
        explanation=rec.explanation,
        reason=rec.reason,
        confidence=rec.confidence,
        status=rec.status.value,
        created_at=rec.created_at,
    )
