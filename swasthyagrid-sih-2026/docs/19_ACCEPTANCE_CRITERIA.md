# 19 — Acceptance Criteria

## Foundation
- Fresh clone can install dependencies.
- `.env.example` is sufficient to understand configuration.
- `.env` is ignored.
- Database migration succeeds.

## Capacity
- Physical vacancy is calculated.
- Effective capacity is calculated.
- Capacity Shadow is calculated.
- Blocker breakdown reconciles exactly.

## Optimisation
- Hard constraints are enforced.
- Recommendation has a machine-readable reason.
- Recommendation includes expected gain.
- No recommendation is auto-executed.

## Forecast
- Forecast endpoint works.
- Forecast has horizon and quality indicator.
- Baseline works with limited history.

## Governance
- Approval creates an audit event.
- Rejection creates an audit event.
- Role permissions prevent unauthorised approval.

## Simulator
- +10/+25/+50% scenarios work.
- Results change consistently.
- Protected reserves are respected.

## District
- Multiple hospitals appear.
- Pressure and effective capacity are comparable.
- Transfer candidates are recommendations only.

## Demo
The full demo can be completed from a fresh browser session without external services except the database.
