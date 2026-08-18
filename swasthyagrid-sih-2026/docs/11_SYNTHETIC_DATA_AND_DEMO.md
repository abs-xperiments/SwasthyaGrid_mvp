# 11 — Synthetic Data and Demo Scenario

## Purpose
Create realistic, internally consistent data without exposing real patient information.

## Main hospital
Use a synthetic district hospital with approximately 500 beds.

Target snapshot:
- total beds: 500;
- occupied: 417;
- physically vacant: 83;
- effective usable: 61;
- Capacity Shadow: 22.

Suggested blockers:
- cleaning: 8;
- staffing: 6;
- oxygen/resource: 4;
- equipment: 2;
- maintenance: 2.

## District
5 hospitals with different specialties and capacity profiles.

## Data generation
Use a fixed random seed for repeatable demos. Generate:
- wards;
- beds;
- encounters;
- admissions;
- discharges;
- staffing;
- resources;
- equipment;
- historical demand.

## Demo sequence
1. Open Overview.
2. Point to 83 physical vacancies.
3. Show 61 effective capacity.
4. Open 22-bed Capacity Shadow.
5. Explain blockers.
6. Open forecast.
7. Run optimiser.
8. Review capacity-release recommendation.
9. Approve it.
10. Open audit trail.
11. Activate +25% surge.
12. Show changed bottleneck and recommendations.
13. Open District Network.
14. Show transfer-review candidate without autonomous transfer.

## Truthfulness
Every page that uses generated data should identify it as synthetic demonstration data where context could be confused with live hospital information.
