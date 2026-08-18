# 20 — First Claude Prompt

Copy the following into Claude Code after opening this repository:

```text
You are the lead full-stack engineer for SwasthyaGrid, a Smart India Hackathon prototype for the problem statement "HOSPITAL BED AND RESOURCE OPTIMISATION PLATFORM".

Read CLAUDE.md, README.md, PROJECT_MANIFEST.md and every document in docs/ before coding.

We have one day to produce a working SIH selection demo. Prioritise a reliable end-to-end vertical slice over unnecessary architecture or documentation.

The core product is:
REAL HOSPITAL STATE → EFFECTIVE CAPACITY → CAPACITY SHADOW → FORECAST → CONSTRAINT OPTIMISATION → ACTION RECOMMENDATION → HUMAN APPROVAL → AUDIT.

The application must work in DEMO_MODE with synthetic data and without ABDM, eHospital, Google, LLM or other external API credentials.

Use Next.js + TypeScript + Tailwind + shadcn/ui for web; FastAPI + Pydantic + SQLAlchemy + PostgreSQL for API; OR-Tools for optimisation; scikit-learn only where justified; Recharts for charts; Leaflet/OpenStreetMap if a map is needed.

Build the working vertical slice first:
1. database + migrations;
2. deterministic synthetic district hospital data;
3. effective capacity engine;
4. Capacity Shadow with exact blocker breakdown;
5. forecast;
6. OR-Tools recommendation engine;
7. recommendation approval;
8. audit log;
9. surge simulator;
10. district network;
11. polished operations dashboard.

Target demo scenario:
500 total beds, 417 occupied, 83 physical vacancies, 61 effective usable beds, 22 Capacity Shadow. Show blockers such as cleaning, staffing, oxygen/resource, equipment and maintenance. Then run a demand surge and show changed recommendations.

Do not build a generic HMIS. Do not use an LLM as the optimisation source of truth. Do not make clinical decisions or autonomous patient transfers.

Inspect the repository first, then implement. Verify every major milestone with tests. Do not stop at scaffolding. Keep the application runnable throughout.
```
