"""Surge allocation must account for beds that free up during the horizon.

Without this, the simulator claims a 500-bed hospital cannot absorb a day of
demand it routinely handles -- the first thing a hospital operator would challenge.
"""

from __future__ import annotations

from app.engine.forecast import expected_releases_by_ward, scale_to_total
from app.seed.plan import PRIMARY


def test_scale_to_total_preserves_exact_integer_sum():
    counts = {"a": 10, "b": 7, "c": 3}
    scaled = scale_to_total(counts, 12)
    assert sum(scaled.values()) == 12
    assert all(v >= 0 for v in scaled.values())
    # Largest ward keeps the largest share.
    assert scaled["a"] >= scaled["b"] >= scaled["c"]


def test_scale_to_total_is_a_no_op_when_under_target(seeded_db):
    counts = {"a": 2, "b": 1}
    assert scale_to_total(counts, 99) == counts
    assert scale_to_total({}, 10) == {}


def test_expected_releases_grow_with_the_horizon(seeded_db):
    six = sum(expected_releases_by_ward(seeded_db, PRIMARY.id, 6).values())
    day = sum(expected_releases_by_ward(seeded_db, PRIMARY.id, 24).values())
    assert 0 < six <= day


def test_releases_are_attributed_to_real_wards(seeded_db):
    releases = expected_releases_by_ward(seeded_db, PRIMARY.id, 24)
    ward_ids = {w.id for w in PRIMARY.wards}
    assert set(releases).issubset(ward_ids)
