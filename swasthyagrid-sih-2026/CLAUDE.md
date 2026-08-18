# SwasthyaGrid — Claude Working Contract

## Mission
Build **SwasthyaGrid**, a government-hospital-ready hospital bed and resource optimisation platform for the Smart India Hackathon problem statement:

> HOSPITAL BED AND RESOURCE OPTIMISATION PLATFORM

The product must be a working, demoable operational decision-support system, not a generic hospital dashboard.

## Non-negotiable product principle
Do not optimise "bed count". Optimise **usable care capacity**.

A physically empty bed is not necessarily usable. A bed may be blocked by:
- cleaning/disinfection pending
- oxygen/monitor/equipment unavailable
- required nurse/staff capacity unavailable
- isolation requirement
- specialty/service mismatch
- maintenance
- infection-control reserve
- temporary administrative hold

The system must expose this hidden/blocked capacity and recommend the safest operational action.

## Primary users
1. Hospital administrator / Medical Superintendent
2. Bed manager / admission desk
3. Nursing superintendent / ward in-charge
4. Emergency department coordinator
5. District health operations officer

Do not design primarily for patients. This is an operational platform used by authorised hospital staff.

## Safety boundary
This is a decision-support system. It must NEVER:
- diagnose patients
- prescribe treatment
- autonomously admit/transfer a patient
- override a clinician
- claim a prediction is medically certain
- expose patient-identifiable data in the public dashboard

All optimisation recommendations require authorised human confirmation.

## Prototype-first rule
Every major feature must be demonstrable with synthetic data.

The prototype must work even without:
- hospital APIs
- ABDM credentials
- paid APIs
- live patient data
- external LLM APIs

Create a realistic synthetic district dataset and a deterministic demo scenario.

## Technical direction
Preferred architecture:
- Frontend: Next.js + TypeScript + Tailwind CSS + shadcn/ui
- Backend: Python FastAPI
- Database: PostgreSQL
- Optimisation: OR-Tools
- ML: scikit-learn / LightGBM only where justified
- Charts: Recharts
- Maps: Leaflet/OpenStreetMap
- Auth: JWT + RBAC for prototype
- Deployment: Railway
- Containerisation: Docker

Do not introduce unnecessary microservices.

## AI principle
Use ML for forecasting and anomaly detection. Use deterministic optimisation for allocation.

Recommended split:
ML:
- expected discharge-window prediction
- arrival/admission demand forecast
- bottleneck/anomaly detection

Optimisation:
- bed assignment
- resource bundle matching
- inter-ward balancing
- district transfer recommendations
- surge allocation

The LLM, if used, is only for explanation/query assistance. It must not be the source of truth for operational decisions.

## Build order
1. Product skeleton
2. Data model
3. Synthetic data generator
4. Hospital operations dashboard
5. Effective Capacity Engine
6. Bed/resource optimisation engine
7. Forecasting
8. What-if surge simulator
9. District network view
10. Audit/RBAC
11. Integration adapters
12. Testing
13. Railway deployment
14. Demo hardening

## Coding rules
- TypeScript strict mode.
- Python type hints.
- Pydantic schemas.
- Small modules.
- No hardcoded secrets.
- `.env.example` only; real secrets stay outside Git.
- Every optimisation result must include a machine-readable reason.
- Every recommendation must have a confidence/constraint explanation.
- Never hide the raw input state from the operator.
- Prefer boring, reliable code over clever abstractions.

## Definition of done
A fresh developer can clone the repository, configure `.env`, run the stack, load demo data, and complete the full SIH demo flow without external hospital access.

Before declaring a feature complete:
- test it
- show it in the UI
- document it
- add synthetic data
- ensure graceful empty/error states
