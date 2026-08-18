# 14 — Claude Execution Plan

## Operating mode
Claude is the primary coding agent. It should work in controlled milestones and verify each milestone before moving on.

## Phase 0 — Inspect
Read all docs, inspect repository, identify contradictions, verify environment.

## Phase 1 — Foundation
Create Next.js + FastAPI structure, PostgreSQL connection, migrations, health endpoints, shared configuration.

## Phase 2 — Data
Create schema and deterministic synthetic generator.

## Phase 3 — Capacity Engine
Implement bed states, blockers, Effective Capacity and Capacity Shadow.

## Phase 4 — Optimisation
Implement OR-Tools constraints and recommendation generation.

## Phase 5 — Forecasting
Implement baseline forecast, validation and scenario-aware forecast.

## Phase 6 — UI
Build command centre and critical workflow.

## Phase 7 — Governance
RBAC, approval workflow, audit.

## Phase 8 — District + Simulator
Build network view and surge simulation.

## Phase 9 — CSV
Template, validation, import and preview.

## Phase 10 — Test
Run unit/integration/E2E tests and fix defects.

## Phase 11 — Deploy
Railway deployment and production configuration.

## Phase 12 — Demo hardening
Freeze dataset, polish critical path, add fallback states and rehearse.

## Claude rules
Never rewrite working components without reason. Never introduce paid services without approval. Never claim an external integration is live when it is not.
