# SwasthyaGrid

## Hospital Capacity & Resource Intelligence for Public Hospitals

**Smart India Hackathon prototype — HOSPITAL BED AND RESOURCE OPTIMISATION PLATFORM**

SwasthyaGrid is an operational decision-support platform designed for Indian government hospitals. It converts fragmented bed/resource status into a live **usable-care-capacity model**, forecasts near-term pressure, and generates explainable optimisation recommendations for hospital and district operators.

### The core idea

Most systems answer:

> "How many beds are empty?"

SwasthyaGrid answers:

> "How much safe, staffed, equipped, clinically appropriate capacity can we actually use right now — and what will become available next?"

### What makes it different

- **Effective Capacity Engine** — distinguishes physical beds from usable beds.
- **Capacity Shadow Detection** — identifies empty-but-unusable capacity and why it is blocked.
- **Care Resource Bundling** — matches beds with oxygen, monitors, staffing, isolation and specialty constraints.
- **Near-term Forecasting** — predicts demand and likely bed releases.
- **Optimisation Engine** — generates constrained recommendations rather than arbitrary AI suggestions.
- **District Balancing** — identifies safe load-balancing opportunities across public hospitals.
- **Surge Simulator** — tests dengue/heatwave/flood/outbreak-style demand shocks.
- **Human-in-the-loop governance** — every action is reviewable, overridable and auditable.
- **Low-bandwidth/manual mode** — useful even before deep hospital-system integration.
- **ABDM-compatible integration path** — designed as an operational layer that can connect to existing HMIS/HIS systems rather than replacing them.

## Important scope

This prototype is **not**:
- an EHR/HMIS replacement
- a clinical diagnosis engine
- a prescription system
- an autonomous patient-transfer system
- a public "bed booking" portal

It is an operational capacity intelligence and optimisation layer.

## Demo

The primary demo scenario should show:

1. A district has 5 government hospitals.
2. Hospital A appears to have 22 empty beds.
3. The platform detects that only 9 are actually usable because of staffing, cleaning, equipment and isolation constraints.
4. It predicts that 6 more beds will become available in the next 12 hours.
5. A sudden emergency surge is simulated.
6. The optimiser identifies the best ward/hospital allocation while protecting emergency and critical-care reserves.
7. The district view identifies one hospital under pressure and another with compatible capacity.
8. The operator reviews and confirms a recommendation.
9. The action is written to the audit log.

## Architecture

```text
                 ┌───────────────────────────┐
                 │ Existing HMIS / eHospital │
                 │ CSV / Manual Entry / API   │
                 └─────────────┬─────────────┘
                               │
                    ┌──────────▼──────────┐
                    │ Data Normalisation   │
                    │ + Validation Layer   │
                    └──────────┬──────────┘
                               │
        ┌──────────────────────▼─────────────────────┐
        │        Hospital Capacity Twin              │
        │ beds + staffing + equipment + constraints │
        └───────┬─────────────┬─────────────┬────────┘
                │             │             │
        ┌───────▼──────┐ ┌────▼─────┐ ┌────▼────────┐
        │ Forecasting  │ │ Optimiser │ │ Anomaly /   │
        │ 6/12/24/48h  │ │ OR-Tools  │ │ bottleneck  │
        └───────┬──────┘ └────┬─────┘ └────┬────────┘
                └─────────────┼──────────────┘
                              │
                    ┌─────────▼─────────┐
                    │ Decision Layer    │
                    │ recommendations + │
                    │ explanations       │
                    └─────────┬─────────┘
                              │
             ┌────────────────▼────────────────┐
             │ Next.js Operations Command UI   │
             │ Hospital | District | Simulator │
             └─────────────────────────────────┘
```

## Tech stack

| Layer | Technology |
|---|---|
| Web UI | Next.js, TypeScript, Tailwind CSS, shadcn/ui |
| Charts | Recharts |
| Maps | Leaflet + OpenStreetMap |
| API | FastAPI |
| Validation | Pydantic |
| Database | PostgreSQL |
| ORM | SQLAlchemy |
| Optimisation | Google OR-Tools |
| ML | scikit-learn / LightGBM |
| Auth | JWT + RBAC |
| Testing | Pytest + Vitest/Playwright |
| Packaging | Docker |
| Deployment | Railway |
| Version control | Git/GitHub |

## Data modes

### Mode A — Demo
Synthetic data. No external credentials.

### Mode B — CSV
Hospital staff uploads a standard template.

### Mode C — HMIS adapter
A connector transforms an existing HMIS/eHospital feed into the canonical SwasthyaGrid schema.

### Mode D — Future ABDM ecosystem integration
Integration is designed around India's interoperable digital-health ecosystem. Actual production integration requires authorised onboarding, security review and credentials.

## Security

Never put real credentials in Git.

Use:
- `.env.example`
- Railway environment variables
- hashed passwords
- least-privilege roles
- audit logs
- HTTPS
- synthetic data for the public demo

## Repository status

This repository is intentionally designed as the **foundation for Claude Code/Cowork development**. See `CLAUDE.md` for the build contract and `docs/` for the complete product specification.
