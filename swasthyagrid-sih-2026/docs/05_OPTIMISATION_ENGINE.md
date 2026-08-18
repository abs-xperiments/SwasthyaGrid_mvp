# 05 — Optimisation Engine

## Goal
Generate safe, explainable operational recommendations under explicit constraints.

## Solver
Google OR-Tools CP-SAT or linear/integer optimisation as appropriate.

## Decision variables
Examples:
- assign care requirement to compatible bed;
- prioritise cleaning/release tasks;
- allocate limited equipment;
- allocate available staff capacity;
- recommend ward balancing;
- rank district transfer-review candidates.

## Hard constraints
- occupied bed cannot be assigned;
- specialty incompatibility prohibited;
- isolation requirement must be satisfied;
- oxygen requirement requires oxygen capability;
- equipment quantity cannot be exceeded;
- staffing cannot exceed available qualified staff;
- protected critical-care reserve cannot be consumed by surge allocation;
- policy-configured reserved beds cannot be assigned without override.

## Soft objectives
Weighted objective should prefer:
1. safety/compatibility;
2. emergency readiness;
3. minimising avoidable delay;
4. reducing Capacity Shadow;
5. reducing unnecessary transfers;
6. balancing ward load;
7. preserving reserves.

## Recommendation output
Every result must include:
- action;
- expected capacity gain;
- resources affected;
- constraints satisfied;
- constraints that prevented alternatives;
- priority;
- confidence or scenario sensitivity;
- timestamp.

## Explainability
Do not expose raw solver internals to judges. Translate solver output into operational language while retaining a machine-readable reason object.

## Fallback
If solver fails or input is invalid, return a safe no-action result and validation errors rather than inventing a recommendation.
