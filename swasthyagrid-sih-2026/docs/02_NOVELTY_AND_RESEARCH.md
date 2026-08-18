# 02 — Novelty and Research Strategy

## Core novelty position
Do not claim that hospital bed optimisation, forecasting, or resource allocation was invented by SwasthyaGrid. Prior research and products exist.

The defensible system-level contribution is an India-oriented operational layer that combines:
- capability-aware effective capacity;
- Capacity Shadow as an operational metric;
- explicit blocker/state transitions;
- care-resource bundle matching;
- constrained optimisation;
- near-term forecast-to-action workflow;
- district balancing;
- surge simulation;
- human approval and auditability;
- CSV/manual-first deployment for low-integration environments.

## Signature concept
Capacity Shadow = Physical vacant capacity − Effective operational capacity.

The metric must always have an explainable decomposition into blockers.

## Novelty matrix
| Capability | Existing prior art | SwasthyaGrid treatment |
|---|---|---|
| Bed dashboard | Common | Baseline, not novelty |
| Occupancy | Common | Input |
| Forecasting | Research/industry | Operational forecast |
| Optimisation | Research | Constraint engine |
| Effective capacity | Related concepts | Formal operational model |
| Capacity Shadow | Not assumed universally novel | Product metric; patent search required |
| State transition | Existing workflow concepts | Integrated release pathway |
| Resource bundles | Existing optimisation literature | Unified operator workflow |
| District balancing | Existing research | India public-hospital workflow |
| Surge simulation | Existing disaster research | Same engine as normal operations |
| Audit | Standard | Mandatory trust layer |

## Research requirements
Before patent filing or any public claim of first-of-kind novelty, conduct a professional prior-art search across:
- Google Patents / Espacenet / WIPO;
- IEEE Xplore;
- PubMed;
- Scopus/Web of Science if available;
- Indian government digital-health documentation.

## Research questions
1. How should effective bed capacity be defined for different wards?
2. Which blockers have the largest avoidable delay?
3. Which forecast horizon is actionable for public hospitals?
4. Which optimisation constraints are safety-critical vs policy-configurable?
5. How should uncertainty be displayed to operators?
6. What data can be used without exposing patient identifiers?

## Evidence strategy
The demo should distinguish clearly between:
- measured synthetic data;
- model predictions;
- optimisation recommendations;
- future real-world integration claims.
