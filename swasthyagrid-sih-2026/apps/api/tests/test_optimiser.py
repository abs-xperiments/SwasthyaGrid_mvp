from __future__ import annotations

import pytest

from app.engine.capacity import BLOCKER_ACTIONABLE, compute_hospital_capacity
from app.engine.optimiser import (
    ACUITY_MIX,
    _ward_accepts,
    optimise_capacity_release,
    optimise_surge_allocation,
)
from app.models import BlockerType
from app.seed.plan import PRIMARY


@pytest.fixture(scope="module")
def capacity(seeded_db):
    return compute_hospital_capacity(seeded_db, PRIMARY.id)


@pytest.fixture(scope="module")
def plan(seeded_db, capacity):
    return optimise_capacity_release(seeded_db, capacity)


def test_solver_finds_an_optimal_plan(plan):
    assert plan.solver_status == "OPTIMAL"
    assert plan.actions


def test_plan_recovers_capacity_within_the_shadow(plan, capacity):
    """Hard invariant: you cannot release more beds than are actually blocked."""
    assert 0 < plan.total_gain_beds <= capacity.capacity_shadow
    assert plan.projected_effective_capacity == capacity.effective_capacity + plan.total_gain_beds
    assert plan.residual_shadow == capacity.capacity_shadow - plan.total_gain_beds
    assert plan.residual_shadow >= 0


def test_no_action_exceeds_an_available_spare_pool(seeded_db, plan):
    """Hard constraints: the plan never spends resources the hospital does not have."""
    from app.engine.optimiser import _spare_pools

    pools = _spare_pools(seeded_db, PRIMARY.id)
    used = {"cleaning": 0, "nurses": 0, "oxygen": 0, "monitors": 0}
    for a in plan.actions:
        c = a.reason["resources_consumed"]
        used["cleaning"] += c["cleaning_team_slots"]
        used["nurses"] += c["float_nurses"]
        used["oxygen"] += c["oxygen_points"]
        used["monitors"] += c["monitors"]

    assert used["cleaning"] <= pools["cleaning_teams"] * 2
    assert used["nurses"] <= pools["float_nurses"]
    assert used["oxygen"] <= pools["spare_oxygen"]
    assert used["monitors"] <= pools["spare_monitors"]


def test_unactionable_blockers_are_reported_not_silently_dropped(plan):
    """Maintenance cannot be optimised away, and the plan says so explicitly."""
    assert plan.unactionable
    for u in plan.unactionable:
        assert not BLOCKER_ACTIONABLE[BlockerType(u["blocker"])]
        assert u["why_no_action"]


def test_every_recommendation_carries_a_machine_readable_reason(plan):
    for a in plan.actions:
        r = a.reason
        assert r["solver"] == "CP-SAT"
        assert r["solver_status"] == "OPTIMAL"
        assert r["bed_ids"] and len(r["bed_ids"]) == a.expected_gain_beds
        assert r["constraints_satisfied"]
        assert r["requires_human_approval"] is True
        assert a.explanation and a.action


def test_binding_constraints_explain_what_stopped_a_bigger_plan(plan):
    assert plan.binding_constraints
    assert any("Housekeeping" in b for b in plan.binding_constraints)


def test_no_bed_appears_in_two_actions(plan):
    beds = [b for a in plan.actions for b in a.beds]
    assert len(beds) == len(set(beds))


def test_higher_acuity_wards_are_served_first(plan):
    priorities = [a.priority for a in plan.actions]
    assert priorities == sorted(priorities, reverse=True)


# -- surge allocation ------------------------------------------------------
def test_surge_never_consumes_protected_reserves(seeded_db, capacity):
    surge = optimise_surge_allocation(seeded_db, capacity, 200, 12, 1.5)
    for alloc in surge.allocations:
        ward = next(w for w in capacity.wards if w.ward_id == alloc.ward_id)
        assert alloc.capacity_used <= ward.assignable_capacity
        assert alloc.capacity_used <= ward.effective_capacity - ward.protected_reserve


def test_surge_respects_clinical_compatibility(seeded_db, capacity):
    surge = optimise_surge_allocation(seeded_db, capacity, 200, 12, 1.5)
    for alloc in surge.allocations:
        ward = next(w for w in capacity.wards if w.ward_id == alloc.ward_id)
        if alloc.assigned_critical:
            assert _ward_accepts(ward, "CRITICAL"), ward.ward_name
        if alloc.assigned_high:
            assert _ward_accepts(ward, "HIGH"), ward.ward_name


def test_surge_allocation_never_exceeds_demand(seeded_db, capacity):
    surge = optimise_surge_allocation(seeded_db, capacity, 60, 12, 1.25)
    for acuity in ACUITY_MIX:
        assert surge.allocated[acuity] <= surge.demand[acuity]
        assert surge.unallocated[acuity] == surge.demand[acuity] - surge.allocated[acuity]
        assert surge.unallocated[acuity] >= 0


def test_bigger_surge_leaves_more_patients_unplaced(seeded_db, capacity):
    small = optimise_surge_allocation(seeded_db, capacity, 40, 12, 1.0)
    big = optimise_surge_allocation(seeded_db, capacity, 160, 12, 1.5)
    assert sum(big.unallocated.values()) > sum(small.unallocated.values())
