# 19 — Acceptance Criteria

Status as at 2026-08-19 03:00. ✅ = implemented and covered by an automated test.
Test names refer to `apps/api/tests/`.

## Foundation
- ✅ Fresh clone can install dependencies — `make install`.
- ✅ `.env.example` is sufficient to understand configuration.
- ✅ `.env` is ignored and untracked.
- ✅ Database migration succeeds — `make migrate` (Alembic against PostgreSQL).

## Capacity
- ✅ Physical vacancy is calculated — `test_demo_headline_numbers`
- ✅ Effective capacity is calculated — `test_demo_headline_numbers`
- ✅ Capacity Shadow is calculated — `test_demo_headline_numbers`
- ✅ Blocker breakdown reconciles exactly — `test_capacity_shadow_reconciles_exactly`,
  `test_each_blocked_bed_is_charged_to_exactly_one_blocker`

The demo scenario (500 / 417 / 83 / 61 / 22 with cleaning 8, staffing 6, oxygen 4,
equipment 2, maintenance 2) is **derived by the engine from ward state**, not stored.

## Optimisation
- ✅ Hard constraints are enforced — `test_no_action_exceeds_an_available_spare_pool`
- ✅ Recommendation has a machine-readable reason —
  `test_every_recommendation_carries_a_machine_readable_reason`
- ✅ Recommendation includes expected gain — same test
- ✅ No recommendation is auto-executed — `test_nothing_is_auto_executed`
- ✅ Unactionable blockers are reported, not hidden —
  `test_unactionable_blockers_are_reported_not_silently_dropped`

## Forecast
- ✅ Forecast endpoint works — `test_forecast_returns_horizons_and_declares_its_quality`
- ✅ Forecast has horizon and quality indicator — same test
- ✅ Baseline works with limited history — the learned model is only adopted when it
  beats the seasonal baseline on a time-ordered holdout, and the result is reported.

## Governance
- ✅ Approval creates an audit event — `test_audit_trail_records_who_decided_what`
- ✅ Rejection creates an audit event — same test
- ✅ Role permissions prevent unauthorised approval — `test_viewer_role_cannot_approve`
- ✅ A decision cannot be taken twice — `test_a_decision_cannot_be_taken_twice`
- ✅ Re-running the optimiser never resurrects a decided recommendation —
  `test_rerunning_the_optimiser_never_resurrects_a_decided_recommendation`

## Simulator
- ✅ +10/+25/+50% scenarios work — `test_surge_simulator_scales_demand_consistently`
- ✅ Results change consistently — `test_surge_increases_demand_and_never_reduces_risk`
- ✅ Protected reserves are respected — `test_surge_never_consumes_protected_reserves`
- ✅ Clinical compatibility is a hard constraint — `test_surge_respects_clinical_compatibility`

## District
- ✅ Multiple hospitals appear — `test_district_overview_compares_all_five_hospitals`
- ✅ Pressure and effective capacity are comparable — same test
- ✅ Transfer candidates are recommendations only —
  `test_surge_overflow_raises_transfer_reviews_not_transfers`

## Demo
- ✅ The full demo can be completed from a fresh browser session without external
  services except the database. Walked end to end in a browser, and covered by
  `test_api_demo_flow.py`.

## Not yet implemented
- ⬜ CSV import (Mode B, `docs/18`) — schema is specified; importer is not built.
- ⬜ Playwright end-to-end test — the API-level demo-flow test covers the same path.
- ⬜ Railway deployment — configuration documented in `docs/13`, not yet deployed.
