# 08 — UI/UX Specification

## Design goal
Make the system feel like a government operations command centre, not a student CRUD dashboard.

## Primary navigation
- Overview
- Capacity
- Beds
- Resources
- Forecast
- Recommendations
- District Network
- Surge Simulator
- Audit
- Data Import

## Overview hierarchy
1. Facility and last-update context.
2. Effective Capacity.
3. Physical vacant beds.
4. Capacity Shadow.
5. Current pressure.
6. What needs attention now?
7. What can we do?
8. Forecast chart.
9. Ward bottleneck table.

## Visual language
- professional;
- high contrast;
- restrained colour use;
- accessible status indicators;
- no decorative 3D effects that reduce clarity;
- responsive desktop-first.

## Critical interactions
### Capacity card
Click → blocker breakdown.

### Recommendation
Click → explanation → impacted beds/resources → approve/reject/review.

### Surge simulator
Slider/buttons → recompute metrics and recommendation set.

### District network
Select hospital → compare effective capacity and pressure.

## Empty/error states
Every page must handle:
- no data;
- stale data;
- failed import;
- failed optimisation;
- insufficient forecast history.
