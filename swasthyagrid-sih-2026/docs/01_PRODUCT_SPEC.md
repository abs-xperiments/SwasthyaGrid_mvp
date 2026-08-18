# 01 — Product Specification

## Product
SwasthyaGrid — Hospital Capacity & Resource Intelligence Platform.

## SIH problem statement
HOSPITAL BED AND RESOURCE OPTIMISATION PLATFORM.

## Product thesis
The hospital does not need another bed counter. It needs an operational capacity intelligence layer that answers: how much care capacity is usable now, why capacity is blocked, what will change next, and which safe operational action can release or rebalance capacity.

## Primary outcomes
- Increase usable capacity without building new beds.
- Reduce avoidable bed-release delays.
- Detect staffing/equipment/resource bottlenecks.
- Improve surge readiness.
- Support district-level balancing.
- Preserve human accountability.

## Users
1. Medical superintendent / hospital administrator.
2. Bed manager / admission desk.
3. Nursing superintendent / ward in-charge.
4. Emergency coordinator.
5. District health operations officer.

## Core workflows
### A. Current capacity
Dashboard → ward → bed → blockers → effective capacity.

### B. Release capacity
Discharge/bed state changes → blocker identification → prioritised release recommendation → human approval → audit.

### C. Forecast
Historical admissions/discharges → demand forecast → projected effective capacity → risk window.

### D. Allocate
Care requirement bundle → compatible beds/resources → constrained optimisation → ranked recommendations.

### E. Surge
Choose +10/+25/+50% demand → recompute state → bottlenecks → recommended actions.

### F. District balance
Compare hospitals → identify compatible spare capacity → transfer-review recommendation → human decision.

## Non-goals
No diagnosis, prescribing, autonomous transfer, autonomous discharge, public booking, or replacement of HMIS/EHR.

## Demo success criteria
A judge can understand the Capacity Shadow concept in under 60 seconds and complete one end-to-end operational scenario without developer assistance.
