"""The capacity engine is the product. These tests pin its behaviour exactly."""

from __future__ import annotations

from sqlalchemy import select

from app.engine.capacity import (
    BLOCKER_PRECEDENCE,
    compute_district_capacity,
    compute_hospital_capacity,
)
from app.models import BlockerType, Resource
from app.seed.plan import DISTRICT_NAME, PRIMARY


def test_demo_headline_numbers(seeded_db):
    """The SIH demo scenario, derived from raw state -- never hardcoded."""
    cap = compute_hospital_capacity(seeded_db, PRIMARY.id)

    assert cap.total_beds == 500
    assert cap.occupied == 417
    assert cap.physical_vacant == 83
    assert cap.effective_capacity == 61
    assert cap.capacity_shadow == 22


def test_blocker_breakdown_matches_specification(seeded_db):
    cap = compute_hospital_capacity(seeded_db, PRIMARY.id)

    assert cap.blockers[BlockerType.CLEANING] == 8
    assert cap.blockers[BlockerType.STAFFING] == 6
    assert cap.blockers[BlockerType.OXYGEN] == 4
    assert cap.blockers[BlockerType.EQUIPMENT] == 2
    assert cap.blockers[BlockerType.MAINTENANCE] == 2


def test_capacity_shadow_reconciles_exactly(seeded_db):
    """Invariant: shadow == sum of blockers, at ward and hospital level, everywhere."""
    for cap in compute_district_capacity(seeded_db, DISTRICT_NAME):
        assert cap.capacity_shadow == sum(cap.blockers.values()), cap.hospital_id
        assert cap.capacity_shadow == len(cap.blocked_beds), cap.hospital_id
        for ward in cap.wards:
            assert ward.capacity_shadow == sum(ward.blockers.values()), ward.ward_id
            assert ward.physical_vacant == ward.effective_capacity + ward.capacity_shadow


def test_each_blocked_bed_is_charged_to_exactly_one_blocker(seeded_db):
    cap = compute_hospital_capacity(seeded_db, PRIMARY.id)
    bed_ids = [b.bed_id for b in cap.blocked_beds]
    assert len(bed_ids) == len(set(bed_ids))


def test_effective_capacity_never_exceeds_physical(seeded_db):
    for cap in compute_district_capacity(seeded_db, DISTRICT_NAME):
        assert cap.effective_capacity <= cap.physical_vacant
        assert cap.physical_vacant <= cap.total_beds
        assert cap.occupied + cap.physical_vacant == cap.total_beds
        for ward in cap.wards:
            assert 0 <= ward.effective_capacity <= ward.physical_vacant


def test_available_resources_never_exceed_total(seeded_db):
    for r in seeded_db.scalars(select(Resource)):
        assert 0 <= r.available_qty <= r.total_qty, r.id


def test_recorded_resource_counts_agree_with_derived(seeded_db):
    """No silent disagreement between what wards report and what occupancy implies."""
    for cap in compute_district_capacity(seeded_db, DISTRICT_NAME):
        assert cap.data_quality_warnings == [], cap.hospital_id


def test_district_has_five_hospitals_and_full_blocker_taxonomy(seeded_db):
    caps = compute_district_capacity(seeded_db, DISTRICT_NAME)
    assert len(caps) == 5
    assert caps[0].is_primary

    seen = {b for cap in caps for b, n in cap.blockers.items() if n}
    # Every blocker in the taxonomy is exercised somewhere in the district, so the
    # demo is not quietly showing a partial model.
    assert seen == set(BLOCKER_PRECEDENCE)


def test_effective_occupancy_is_higher_than_raw_occupancy(seeded_db):
    """The headline insight: measuring against usable capacity changes the picture."""
    cap = compute_hospital_capacity(seeded_db, PRIMARY.id)
    assert cap.occupancy_rate == 83.4
    assert cap.effective_occupancy == 87.2
    assert cap.shadow_rate == 26.5
