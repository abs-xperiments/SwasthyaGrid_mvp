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

The prototype runs entirely on a deterministic synthetic district — no ABDM, eHospital,
Google, LLM or other external credentials are required.

### The scenario

Government District Headquarters Hospital, Ranipet — 500 beds, 417 occupied:

| Measure | Value |
|---|---|
| Physically vacant beds | **83** |
| Effective usable capacity | **61** |
| **Capacity Shadow** | **22** |
| Raw occupancy | 83.4% |
| Effective occupancy | **87.2%** |

The 22-bed shadow decomposes exactly: cleaning 8, staffing 6, oxygen 4, equipment 2,
maintenance 2.

**These numbers are derived, not stored.** The seed describes hospital state — bed
states, nurse rosters, installed oxygen points, monitors — and the capacity engine
computes 83/61/22 from it. `apps/api/tests/test_capacity_engine.py` asserts the exact
figures, so the demo cannot silently drift from the specification.

### Demo path

1. **Overview** — 83 physically vacant, but only 61 usable.
2. **Capacity Shadow** — open the 22-bed breakdown; every blocked bed names its blocker.
3. **Capacity & Beds** — bed board shows beds marked *available* by the ward that are
   still unusable, e.g. *"Ward is staffed for 85 of 90 beds (17/18 nurses at 1:5)"*.
4. **Forecast** — projected demand, expected releases, and hours of headroom, with the
   model's validation result shown rather than hidden.
5. **Recommendations** — run the OR-Tools CP-SAT optimiser: **61 → 76 usable beds**,
   shadow 22 → 7, with the binding constraints that stopped a larger plan and an
   explicit statement of the 2 maintenance beds it cannot release.
6. **Approve** — the action is applied to hospital state and effective capacity moves.
7. **Audit Trail** — who decided what, with capacity before and after.
8. **Surge Simulator** — +25% dengue surge; recommendations and bottlenecks change.
9. **District Network** — one facility at CRITICAL pressure, another with compatible
   spare capacity, raised as a *transfer review* for human decision.

## Quickstart

Requires [uv](https://docs.astral.sh/uv/), Node 20+, and a PostgreSQL database.

```bash
cp .env.example .env          # then set DATABASE_URL and JWT_SECRET
cp apps/web/.env.example apps/web/.env.local

make install                  # install API + web dependencies
make demo                     # apply migrations and load the demo district

make api                      # terminal 1 — API on :8000  (docs at /docs)
make web                      # terminal 2 — web on :3000
```

Sign in at http://localhost:3000 with one of the demo operators (password
`swasthya2026`):

| Operator | Username | Can approve |
|---|---|---|
| Medical Superintendent | `msuper` | yes |
| Bed Manager | `bedmanager` | yes |
| District Health Officer | `districtops` | no |
| Observer | `viewer` | no |

Useful commands:

```bash
make test    # backend test suite
make lint    # ruff + eslint
make seed    # reset the demo dataset to its known starting state
```

To reset mid-demo, sign in as `msuper` and `POST /api/v1/demo/reset`, or run `make seed`.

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

## Deploying

The web app and the API are separate services. **Netlify can host the Next.js app but
cannot run the Python API**, so the API needs its own host — the repository includes a
blueprint for Render.

| Service | Host | Config |
|---|---|---|
| Web (Next.js) | Netlify | `netlify.toml` |
| API (FastAPI) | Render | `render.yaml` |
| Database | Neon PostgreSQL | `DATABASE_URL` |

Deploy the API first, because the web build bakes the API URL in.

1. **API** — on Render, create a Blueprint from this repository. It reads `render.yaml`
   and prompts for `DATABASE_URL`, `JWT_SECRET` and `CORS_ORIGINS`. `AUTO_INIT_DEMO=true`
   makes the service apply migrations and seed the demo district on first boot, so no
   shell access is needed. Confirm `https://<api-host>/api/v1/ready` reports `seeded: true`.
2. **Web** — on Netlify, import the repository. `netlify.toml` sets the base directory and
   build command. Add one environment variable before deploying:
   `NEXT_PUBLIC_API_BASE = https://<api-host>/api/v1`.
3. **CORS** — set `CORS_ORIGINS` on the API to the Netlify URL, then redeploy the API.

`NEXT_PUBLIC_*` values are baked in at build time, so changing the API URL requires a new
Netlify deploy, not just a restart.

## Repository status

Working prototype. `apps/api` (FastAPI + SQLAlchemy + Alembic + OR-Tools + scikit-learn)
and `apps/web` (Next.js + TypeScript + Tailwind + Recharts) implement the full vertical
slice: database and migrations, deterministic synthetic data, effective capacity engine,
Capacity Shadow, forecasting, constraint optimisation, human approval, audit trail,
surge simulation and the district network view.

See `CLAUDE.md` for the engineering contract, `journal.md` for the decisions behind the
build, and `docs/` for the product specification.

**Not yet built:** CSV import (Mode B, specified in `docs/18`), Playwright end-to-end
tests, and Railway deployment.
