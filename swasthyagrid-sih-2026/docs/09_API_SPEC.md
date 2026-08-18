# 09 — API Specification

## Base
`/api/v1`

## Health
GET `/health`
GET `/ready`

## Dashboard
GET `/dashboard/summary?hospital_id=`
GET `/dashboard/capacity?hospital_id=`

## Beds
GET `/hospitals/{id}/wards`
GET `/wards/{id}/beds`
GET `/beds/{id}`
GET `/beds/{id}/events`

## Resources
GET `/hospitals/{id}/resources`
GET `/wards/{id}/resources`

## Forecast
GET `/forecast?hospital_id=&horizon_hours=`
POST `/forecast/run`

## Optimisation
POST `/optimisation/run`
GET `/recommendations?hospital_id=&status=`
POST `/recommendations/{id}/approve`
POST `/recommendations/{id}/reject`

## Simulator
POST `/simulator/scenario`
POST `/simulator/run`

## District
GET `/districts/{id}/hospitals`
GET `/districts/{id}/network-pressure`

## Imports
POST `/imports/csv`
GET `/imports/{id}`

## Audit
GET `/audit?hospital_id=&from=&to=`

## API rules
- Pydantic request/response models.
- consistent error schema;
- validation errors identify fields/rows;
- idempotent mutation where practical;
- authentication middleware for protected routes;
- no patient-identifying data in dashboard responses.
