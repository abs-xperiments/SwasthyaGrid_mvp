"use client";

import { ShieldCheck, Waves } from "lucide-react";
import * as React from "react";

import { ErrorPanel, PageHeader } from "@/components/domain/states";
import { useSession } from "@/components/session-provider";
import { Badge, toneForLevel } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { api } from "@/lib/api";
import type { SimulationResult } from "@/lib/types";
import { cn } from "@/lib/utils";

const EVENTS = [
  { id: "GENERIC", label: "Generic demand surge" },
  { id: "DENGUE", label: "Seasonal fever / dengue" },
  { id: "HEATWAVE", label: "Heatwave" },
  { id: "FLOOD", label: "Flood / displacement" },
  { id: "RESPIRATORY", label: "Respiratory outbreak" },
  { id: "MASS_CASUALTY", label: "Mass-casualty incident" },
];
const LEVELS = [10, 25, 50];

export default function SimulatorPage() {
  const { hospitalId } = useSession();
  const [event, setEvent] = React.useState("DENGUE");
  const [pct, setPct] = React.useState(25);
  const [result, setResult] = React.useState<SimulationResult | null>(null);
  const [busy, setBusy] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);

  async function run(level = pct, evt = event) {
    setBusy(true);
    setError(null);
    try {
      setResult(await api.simulate(hospitalId, level, evt, 24));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Simulation failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-5">
      <PageHeader
        title="Surge simulator"
        subtitle="Runs the same forecast, capacity and optimisation engines against an inflated demand curve. There is no separate simulation logic — what you see here is what the platform would do in a real surge."
      />

      <Card>
        <CardHeader>
          <CardTitle>Scenario</CardTitle>
          <CardDescription>
            Operational demand scenarios only. These shape which capability comes under
            pressure first; they do not model treatment.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="flex flex-wrap gap-2">
            {EVENTS.map((e) => (
              <button
                key={e.id}
                onClick={() => setEvent(e.id)}
                className={cn(
                  "rounded-lg border px-3 py-1.5 text-xs transition-colors",
                  event === e.id
                    ? "border-accent/60 bg-accent/10 text-accent"
                    : "border-line bg-panel2 text-muted hover:text-fg",
                )}
              >
                {e.label}
              </button>
            ))}
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <span className="text-xs text-muted">Demand increase</span>
            {LEVELS.map((l) => (
              <button
                key={l}
                onClick={() => setPct(l)}
                className={cn(
                  "tabular rounded-lg border px-4 py-1.5 text-xs font-semibold transition-colors",
                  pct === l
                    ? "border-amber-500/60 bg-amber-500/10 text-amber-300"
                    : "border-line bg-panel2 text-muted hover:text-fg",
                )}
              >
                +{l}%
              </button>
            ))}
            <Button size="sm" onClick={() => run()} disabled={busy} className="ml-auto">
              <Waves className="h-3.5 w-3.5" />
              {busy ? "Recomputing…" : "Run surge"}
            </Button>
          </div>
        </CardContent>
      </Card>

      {error && <ErrorPanel message={error} onRetry={() => run()} />}

      {result && (
        <>
          <Card className="border-amber-500/40">
            <CardContent className="pt-4">
              <p className="text-sm leading-relaxed text-fg">{result.narrative}</p>
            </CardContent>
          </Card>

          <div className="grid gap-4 lg:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle>Baseline vs surge — next {result.horizon_hours} hours</CardTitle>
              </CardHeader>
              <CardContent>
                <table className="w-full text-xs">
                  <thead className="text-[10px] uppercase tracking-widest text-muted">
                    <tr className="border-b border-line">
                      <th className="pb-2 text-left font-medium">Measure</th>
                      <th className="pb-2 text-right font-medium">Baseline</th>
                      <th className="pb-2 text-right font-medium">+{result.surge_pct}%</th>
                    </tr>
                  </thead>
                  <tbody>
                    <CompareRow
                      label="Expected arrivals"
                      a={result.baseline.expected_arrivals}
                      b={result.surged.expected_arrivals}
                    />
                    <CompareRow
                      label="Expected admissions"
                      a={result.baseline.expected_admissions}
                      b={result.surged.expected_admissions}
                    />
                    <CompareRow
                      label="Projected usable capacity"
                      a={result.baseline.projected_effective_capacity}
                      b={result.surged.projected_effective_capacity}
                      lowerIsWorse
                    />
                    <CompareRow
                      label="Hours of headroom"
                      a={result.baseline.hours_of_headroom}
                      b={result.surged.hours_of_headroom}
                      lowerIsWorse
                    />
                  </tbody>
                </table>
                <div className="mt-3 flex items-center justify-between border-t border-line pt-3">
                  <span className="text-xs text-muted">Pressure risk</span>
                  <div className="flex gap-2">
                    <Badge tone={toneForLevel(result.baseline.risk)}>
                      base {result.baseline.risk}
                    </Badge>
                    <Badge tone={toneForLevel(result.surged.risk)}>
                      surge {result.surged.risk}
                    </Badge>
                  </div>
                </div>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Can we absorb it?</CardTitle>
                <CardDescription>
                  Allocation solved by CP-SAT under hard clinical-compatibility constraints.
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-3">
                {(["CRITICAL", "HIGH", "ROUTINE"] as const).map((a) => {
                  const demand = result.demand_by_acuity[a] ?? 0;
                  const placed = result.allocated_by_acuity[a] ?? 0;
                  const unplaced = result.unallocated_by_acuity[a] ?? 0;
                  return (
                    <div key={a}>
                      <div className="flex items-center justify-between text-xs">
                        <span className="text-muted">{a} acuity</span>
                        <span className="tabular">
                          <span className="font-semibold text-emerald-300">{placed}</span>
                          <span className="text-muted"> placed / {demand} forecast</span>
                          {unplaced > 0 && (
                            <span className="ml-2 font-semibold text-rose-300">
                              {unplaced} unplaced
                            </span>
                          )}
                        </span>
                      </div>
                      <div className="mt-1 h-2 w-full overflow-hidden rounded-full bg-panel2">
                        <div
                          className="h-full bg-emerald-500"
                          style={{ width: `${demand ? (placed / demand) * 100 : 0}%` }}
                        />
                      </div>
                    </div>
                  );
                })}

                <div className="flex items-start gap-2 rounded-lg border border-emerald-500/30 bg-emerald-500/5 p-3">
                  <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-emerald-400" />
                  <p className="text-[11px] leading-relaxed text-muted">
                    <span className="font-semibold text-emerald-300">
                      {result.protected_reserve_held} protected beds held back.
                    </span>{" "}
                    Emergency and critical-care reserves are a hard constraint: the surge
                    allocation cannot consume them, even when demand is unmet.
                  </p>
                </div>
              </CardContent>
            </Card>
          </div>

          <Card>
            <CardHeader>
              <CardTitle>Ward allocation under surge</CardTitle>
              <CardDescription>
                Where the optimiser would place forecast admissions, respecting oxygen,
                monitoring, specialty and reserve constraints.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <div className="overflow-x-auto">
                <table className="w-full min-w-[640px] text-left text-xs">
                  <thead className="text-[10px] uppercase tracking-widest text-muted">
                    <tr className="border-b border-line">
                      <th className="pb-2 font-medium">Ward</th>
                      <th className="pb-2 text-right font-medium">Critical</th>
                      <th className="pb-2 text-right font-medium">High</th>
                      <th className="pb-2 text-right font-medium">Routine</th>
                      <th className="pb-2 text-right font-medium">Used / assignable</th>
                      <th className="pb-2 text-right font-medium">Reserve held</th>
                    </tr>
                  </thead>
                  <tbody>
                    {result.allocations.map((a) => (
                      <tr key={a.ward_id} className="border-b border-line/60 last:border-0">
                        <td className="py-2 font-medium text-fg">{a.ward_name}</td>
                        <td className="tabular py-2 text-right">{a.assigned_critical || "—"}</td>
                        <td className="tabular py-2 text-right">{a.assigned_high || "—"}</td>
                        <td className="tabular py-2 text-right">{a.assigned_routine || "—"}</td>
                        <td className="tabular py-2 text-right">
                          {a.capacity_used} / {a.capacity_available}
                        </td>
                        <td className="tabular py-2 text-right text-emerald-300">
                          {a.protected_reserve || "—"}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </CardContent>
          </Card>

          {result.recommendations.length > 0 && (
            <Card>
              <CardHeader>
                <CardTitle>How the recommended actions change</CardTitle>
                <CardDescription>
                  Re-solved with the surge&apos;s clinical focus. Approve them on the
                  Recommendations page.
                </CardDescription>
              </CardHeader>
              <CardContent>
                <ol className="space-y-2">
                  {result.recommendations.map((r, i) => (
                    <li key={r.id} className="flex items-start gap-3 text-xs">
                      <span className="tabular mt-0.5 text-muted">{i + 1}.</span>
                      <span className="flex-1 text-fg">{r.action}</span>
                      <span className="tabular font-semibold text-emerald-300">
                        +{r.expected_gain_beds}
                      </span>
                    </li>
                  ))}
                </ol>
              </CardContent>
            </Card>
          )}

          {result.transfer_candidates.length > 0 && (
            <Card className="border-rose-500/30">
              <CardHeader>
                <CardTitle>District transfer reviews raised</CardTitle>
                <CardDescription>
                  Review prompts for a district officer. SwasthyaGrid never initiates a
                  patient transfer.
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-2">
                {result.transfer_candidates.map((c) => (
                  <div key={c.id} className="rounded-lg border border-line bg-panel2/50 p-3">
                    <div className="flex flex-wrap items-center gap-2 text-xs">
                      <Badge tone="bad">{c.acuity_class}</Badge>
                      <span className="font-medium text-fg">
                        {c.source_hospital_name} → {c.target_hospital_name}
                      </span>
                      <span className="tabular text-muted">{c.distance_km} km</span>
                    </div>
                    <p className="mt-1 text-[11px] text-muted">{c.review_reason}</p>
                  </div>
                ))}
              </CardContent>
            </Card>
          )}
        </>
      )}
    </div>
  );
}

function CompareRow({
  label,
  a,
  b,
  lowerIsWorse,
}: {
  label: string;
  a: number;
  b: number;
  lowerIsWorse?: boolean;
}) {
  const worse = lowerIsWorse ? b < a : b > a;
  return (
    <tr className="border-b border-line/60 last:border-0">
      <td className="py-2 text-muted">{label}</td>
      <td className="tabular py-2 text-right">{a}</td>
      <td className={cn("tabular py-2 text-right font-semibold", worse ? "text-amber-300" : "text-fg")}>
        {b}
      </td>
    </tr>
  );
}
