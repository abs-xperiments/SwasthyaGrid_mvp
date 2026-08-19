from __future__ import annotations

import pytest

from app.engine.capacity import compute_hospital_capacity
from app.engine.forecast import HORIZONS, run_forecast
from app.seed.plan import PRIMARY


@pytest.fixture(scope="module")
def forecast(seeded_db):
    cap = compute_hospital_capacity(seeded_db, PRIMARY.id)
    return run_forecast(seeded_db, PRIMARY.id, cap.effective_capacity)


def test_all_horizons_present_and_ordered(forecast):
    assert [h.horizon_hours for h in forecast.horizons] == HORIZONS


def test_forecast_reports_model_choice_and_quality(forecast):
    """A forecast the operator cannot interrogate is a forecast they should not trust."""
    q = forecast.quality
    assert q.selected_model in ("SEASONAL_NAIVE", "GRADIENT_BOOSTING")
    assert q.quality in ("HIGH", "MEDIUM", "LOW")
    assert q.validation_hours > 0
    assert q.baseline_mae > 0
    # The learned model is only ever adopted when it actually beat the baseline.
    if q.selected_model == "GRADIENT_BOOSTING":
        assert q.learned_mae is not None and q.learned_mae < q.baseline_mae


def test_projection_is_non_negative_and_covers_longest_horizon(forecast):
    assert len(forecast.projection) == max(HORIZONS)
    assert all(p.arrivals >= 0 and p.admissions >= 0 for p in forecast.projection)
    assert all(not p.is_actual for p in forecast.projection)


def test_usable_releases_are_limited_by_housekeeping(forecast):
    """A discharged bed is not usable capacity until it has been turned around."""
    for h in forecast.horizons:
        assert h.expected_usable_releases <= h.expected_releases


def test_longer_horizons_accumulate_more_demand(forecast):
    admissions = [h.expected_admissions for h in forecast.horizons]
    assert admissions == sorted(admissions)


def test_surge_increases_demand_and_never_reduces_risk(seeded_db):
    cap = compute_hospital_capacity(seeded_db, PRIMARY.id)
    base = run_forecast(seeded_db, PRIMARY.id, cap.effective_capacity, surge_multiplier=1.0)
    surge = run_forecast(seeded_db, PRIMARY.id, cap.effective_capacity, surge_multiplier=1.5)

    rank = {"LOW": 0, "MODERATE": 1, "HIGH": 2, "CRITICAL": 3}
    for b, s in zip(base.horizons, surge.horizons, strict=True):
        assert s.expected_admissions >= b.expected_admissions
        assert s.projected_effective_capacity <= b.projected_effective_capacity
        assert rank[s.risk] >= rank[b.risk]


def test_forecast_is_deterministic(seeded_db):
    """The demo must reproduce exactly on a reload."""
    cap = compute_hospital_capacity(seeded_db, PRIMARY.id)
    a = run_forecast(seeded_db, PRIMARY.id, cap.effective_capacity)
    b = run_forecast(seeded_db, PRIMARY.id, cap.effective_capacity)
    assert [h.expected_admissions for h in a.horizons] == [
        h.expected_admissions for h in b.horizons
    ]
