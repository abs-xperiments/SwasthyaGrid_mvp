# 12 — Testing and Validation

## Unit tests
Backend:
- effective capacity rules;
- blocker decomposition;
- data validation;
- forecast baseline;
- optimisation constraints;
- recommendation explanation;
- approval transitions.

Frontend:
- critical metric rendering;
- recommendation approval;
- simulator interactions;
- CSV validation states.

## Integration tests
- database migrations;
- API + database;
- import → capacity calculation;
- capacity → optimiser;
- optimiser → recommendation;
- approval → audit.

## End-to-end test
A Playwright test should complete the core demo path:
Dashboard → Capacity Shadow → Recommendation → Approve → Audit → Surge.

## Invariants
- effective capacity ≤ physical capacity;
- available resource ≤ total resource;
- no recommendation violates hard constraints;
- approval changes audit state;
- rejected recommendations cannot appear approved;
- surge cannot consume protected reserves unless explicitly configured.

## Demo acceptance
The application must survive a fresh reload and repeat the demo deterministically.
