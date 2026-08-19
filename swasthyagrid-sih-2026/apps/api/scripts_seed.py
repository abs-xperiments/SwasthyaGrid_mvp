"""Seed the demo district: `uv run python scripts_seed.py`."""

from __future__ import annotations

import sys

from app.db import session_scope
from app.engine.capacity import BLOCKER_LABELS, compute_hospital_capacity
from app.seed.generator import seed_district
from app.seed.plan import PRIMARY


def main() -> int:
    with session_scope() as db:
        counts = seed_district(db)
        db.flush()
        cap = compute_hospital_capacity(db, PRIMARY.id)

    print("seeded:", counts)
    print()
    print(f"  {cap.hospital_name}")
    print(f"  total beds        : {cap.total_beds}")
    print(f"  occupied          : {cap.occupied}")
    print(f"  physical vacant   : {cap.physical_vacant}")
    print(f"  effective capacity: {cap.effective_capacity}")
    print(f"  CAPACITY SHADOW   : {cap.capacity_shadow}")
    for blocker, count in cap.blockers.items():
        if count:
            print(f"      {BLOCKER_LABELS[blocker]:<38} {count}")
    if cap.data_quality_warnings:
        print("  data quality warnings:")
        for w in cap.data_quality_warnings:
            print(f"      {w}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
