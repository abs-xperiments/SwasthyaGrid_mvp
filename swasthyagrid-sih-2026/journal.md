# SwasthyaGrid — engineering journal

Newest entries at the bottom. Decisions and learnings, not keystrokes.

## 2026-08-19 00:20 — Read the whole spec set before writing code
Read `CLAUDE.md`, `README.md`, `PROJECT_MANIFEST.md` and all 23 docs. Verified the
environment first: Neon PostgreSQL 18.4 reachable with an empty schema, Python 3.12
available via uv (OR-Tools has no 3.14 wheels, so 3.12 is pinned), Node 26.

Found one contradiction: `README.md`'s demo narrative says "22 empty beds, 9 usable",
while `docs/11`, `docs/15`, `docs/19` and the build prompt all specify 83 vacant →
61 effective → 22 shadow. Built to 83/61/22 and rewrote the README, since three
documents plus the acceptance criteria agree against one.

Confirmed `.env` is correctly gitignored and untracked despite holding a live Neon
credential.

## 2026-08-19 00:35 — The demo numbers must be *derived*, not stored
The single most important design decision. It would have been far quicker to store
`effective_capacity = 61` and render it. Instead `plan.py` describes a hospital
(ward occupancy, nurse rosters, oxygen points, monitors) and the capacity engine
derives 500 / 417 / 83 / 61 / 22 by applying its normal rules with no special cases.

Ward-level design that makes the arithmetic land exactly:
- cleaning 8, maintenance 2 → recorded bed states;
- staffing 6 → General Medicine Male 2, Female 3, Orthopaedics 1, from
  `floor(nurses_on_shift × sanctioned_ratio) − occupied`;
- oxygen 4 → HDU 2, Isolation 2, from installed points minus points in use;
- equipment 2 → ICU, from monitors installed minus monitors in use.

`tests/test_capacity_engine.py` asserts the exact figures. If a roster number in
the plan changes, the test fails — which is the point. A demo whose headline number
cannot be traced back to ward state is a mock, and judges ask exactly that question.

Blockers are applied in a strict precedence order and each blocked bed is charged
to exactly one blocker, so the breakdown always reconciles to the shadow total.
That reconciliation is asserted as an invariant at ward and hospital level.

## 2026-08-19 01:05 — Made the synthetic dataset internally consistent
The first forecast run exposed a real bug in the data, not the model: demand history
generated ~67 admissions/day while encounter length-of-stay implied ~110 discharges/day.
The hospital would have quietly drained, and any judge who multiplied the numbers
would have caught it.

Fixed by deriving demand from the ward plan instead of hand-picking it:
`expected_daily_discharges()` sums `occupied × 24 / los_hours` per ward, and both the
arrival rate and the discharge profile are scaled from it. Admissions and discharges
now balance at stable occupancy. Headline capacity numbers were unaffected — the
capacity engine does not depend on the demand model, which is the separation we want.

## 2026-08-19 01:20 — Housekeeping throughput is the honest bottleneck
A discharged bed is not usable capacity the moment it empties; it enters the Capacity
Shadow as a cleaning blocker until a team turns it around. The forecast therefore caps
usable releases at the hospital's actual cleaning-team throughput (teams × ~1 bed/hour)
rather than counting every projected discharge as capacity.

This is what produces the strongest line in the demo: over 24 hours the constraint is
housekeeping throughput, not the bed count.

Also switched forecast risk from absolute bed thresholds to **hours of headroom**
(`projected capacity ÷ forecast admission rate`). Absolute thresholds meant different
things at a 500-bed DHQ and a 60-bed CHC; headroom is scale-free and is what an
operator actually needs to know.

## 2026-08-19 01:30 — scikit-learn is offered, not assumed
Per `docs/06`, the baseline is seasonal-naive (same weekday-hour, averaged over recent
weeks). A `HistGradientBoostingRegressor` is fitted alongside it and adopted **only**
if it beats the baseline by >2% on a time-ordered holdout. On the current synthetic
data it does not, and the API says so on screen: "Seasonal baseline retained: the
learned model did not beat it (3.22 vs 3.15 MAE on 111h held out)."

Reporting a negative result is better engineering than quietly shipping the fancier
model, and it is a stronger answer to "why ML here?" than a hand-wave.

## 2026-08-19 01:50 — Two CP-SAT models, and honest "no action"
`optimise_capacity_release` decides which shadow beds to recover subject to the
hospital's real spare pools (3 housekeeping teams, 2 float nurses, 3 portable oxygen
points, 1 spare monitor). Every pool binds, so the solver must make genuine
trade-offs: it funds ICU monitoring and HDU oxygen first, and leaves Orthopaedics
unstaffed because the float pool runs out. Result: 61 → 76 effective, shadow 22 → 7.

Maintenance is explicitly *not* actionable. Rather than dropping those beds silently,
the plan reports them with a reason ("requires an engineering work order"). An
optimiser that pretends it can fix a broken bed frame destroys operator trust.

`optimise_surge_allocation` places forecast admissions by acuity under hard clinical
compatibility rules and cannot consume protected emergency/critical reserves — even
when demand goes unmet. Unmet critical demand becomes a district transfer *review*.

## 2026-08-19 02:10 — Approval changes hospital state, or it means nothing
Approving a recommendation applies it inside one transaction: cleaning beds move to
AVAILABLE, float nurses join the ward roster, oxygen points and monitors move from
the spare pool into the ward, and the spare pool is decremented. The next capacity
computation then genuinely reflects the decision, and the audit event records
effective capacity before and after.

Verified through the real UI, not just tests: "Approved. Effective capacity 61 → 62
beds (+1). Action logged to the audit trail."

Rejection changes nothing but is recorded. A decision cannot be taken twice (409).
VIEWER role gets 403 on approve — asserted in the API tests.

## 2026-08-19 02:30 — SVG district map instead of Leaflet/OpenStreetMap
`docs/23` allows a map "if needed". Chose a self-contained SVG with facilities
positioned by their real coordinates over Leaflet + OSM tiles, because the demo must
not depend on venue internet for tile fetches, and street-level geography adds nothing
to the operational question of which facility can absorb load. Circle size is bed
count, colour is pressure. Revisit if a real deployment needs routing or travel time.

## 2026-08-19 03:10 — Three bugs the tests and the documented path caught

Worth recording, because each was invisible from the happy path.

1. **`.env.example` silently blanked real secrets.** Adding the template broke
   `make demo`: pydantic-settings gives *later* `env_file` entries precedence, so the
   template's empty `JWT_SECRET` overrode the real `.env`. Only the real `.env` is a
   config source now. Found by running the quickstart exactly as documented.

2. **Recommendation ids were reused across optimiser runs.** Ids were
   `REC-{hospital}-{scenario}-{index}`, so a second run merged onto the first run's
   rows — resetting an **approved** recommendation to PENDING and erasing the record
   of a decision an accountable operator had taken. Ids now carry a per-run token and
   rows are inserted, never merged. Regression test:
   `test_rerunning_the_optimiser_never_resurrects_a_decided_recommendation`.

3. **Surge allocation ignored discharges.** The simulator counted only capacity usable
   *right now*, so a +25% surge reported "80 patients cannot be placed" at a 500-bed
   hospital that routinely handles that load — the first thing an operator would
   challenge. Wards are now credited with the beds they expect to release inside the
   horizon, capped at housekeeping throughput and apportioned by largest remainder.
   The surge now degrades believably: absorbed at baseline, routine overflow at +25%,
   critical overflow only at +50%.

Also moved the simulator's default horizon from 12h to 24h. At 12h the discharge wave
still absorbs the surge and both baseline and surge read LOW, which tells an operator
nothing; 24h is the window that actually informs surge planning.

## 2026-08-19 07:10 — Neon's pooled endpoint leaks session state between clients

Isolating the test suite from the demo data took four attempts and taught me
something about Neon worth writing down.

**Goal:** stop `pytest` clearing the demo dataset (one DATABASE_URL, and the test
fixtures call `seed_district()`, which deletes every row).

**Attempt 1 — `search_path` as a libpq startup option.** Rejected outright:
`unsupported startup parameter in options: search_path`. Neon's pooled endpoint
does not accept it.

**Attempt 2 — `SET search_path` per connection, via a SQLAlchemy `connect` event.**
This appeared to work: `current_schema()` returned `swasthyagrid_test` on all
pooled connections, and the tests passed. But demo data kept vanishing, and
*inconsistently* — surviving one full run, destroyed the next.

That inconsistency was the clue. **Neon's `-pooler` endpoint does not reliably
reset session state between clients.** A `SET search_path` issued by one connection
stays on the server-side connection and is inherited by whoever gets it next. So my
test suite silently repointed unrelated connections — including the application's
and my own verification scripts' — at the test schema. At one point a script that
should have written to `public` wrote 9 rows into `swasthyagrid_test` instead, which
is why "before" and "after" measurements kept contradicting each other.

It also cost me two false conclusions: a probe registered on `app.db.engine` reported
"0 writes" while the *test* engine did the damage, and a pytest plugin I thought was
watching for leaks never loaded at all (`ImportError: No module named 'tests'`), so
its silence meant nothing. Both times I had evidence of absence that was really
absence of evidence.

**Attempt 3/4 — name the schema in the SQL.** `make_engine(schema=...)` now applies
`execution_options(schema_translate_map={None: schema})`, so every statement renders
as `<schema>.<table>`. This carries no session state, so the pooler cannot corrupt
it. The application engine is pinned to `public` explicitly for the same reason —
it is now immune to whatever search_path a recycled pooled connection arrives with.

Verified: with 9 recommendations and an audit trail in `public`, a full 59-test run
leaves them untouched.

**Rule for this codebase: never issue `SET search_path` against a pooled Neon
connection.** If a component needs a specific schema, put it in the SQL.

## 2026-08-19 07:20 — Status
Working end to end: migrations, deterministic seed, capacity engine, Capacity Shadow,
forecast, both optimisers, approval, audit, surge simulator, district network and the
operations console.

59 backend tests pass; ruff and eslint clean; the web app builds; and the full demo
path has been walked in a real browser — optimiser run, recommendation approved,
capacity moved 61 → 62, audit entry written.

The test suite runs in its own `swasthyagrid_test` schema, so running tests no longer
destroys demo state — verified by leaving real approvals in place across a full run.

Known gaps, deliberately deferred: CSV import (`docs/18` Mode B) is specified but not
built; there is no Playwright E2E test (the API-level demo-flow test covers the same
path); Railway deployment is configured but not performed.
