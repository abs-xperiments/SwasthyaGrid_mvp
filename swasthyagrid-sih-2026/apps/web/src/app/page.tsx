"use client";

import { ArrowRight, ShieldAlert } from "lucide-react";
import Link from "next/link";
import * as React from "react";

import { CapacityWaterfall } from "@/components/domain/capacity-waterfall";
import { Metric } from "@/components/domain/metric";
import { ErrorPanel, LoadingPanel, PageHeader } from "@/components/domain/states";
import { useSession } from "@/components/session-provider";
import { Badge, toneForLevel } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { api } from "@/lib/api";
import { useAsync } from "@/lib/use-async";
import { fmtTime } from "@/lib/utils";

export default function OverviewPage() {
  const { hospitalId } = useSession();

  const capacity = useAsync(() => api.capacity(hospitalId), [hospitalId]);
  const forecast = useAsync(() => api.forecast(hospitalId), [hospitalId]);

  if (!hospitalId || capacity.loading) return <LoadingPanel rows={4} />;
  if (capacity.error) return <ErrorPanel message={capacity.error} onRetry={capacity.reload} />;
  if (!capacity.data) return null;

  const c = capacity.data;
  const h12 = forecast.data?.horizons.find((h) => h.horizon_hours === 12);

  // Wards ranked by how little usable capacity they have left relative to demand.
  const bottlenecks = [...c.wards]
    .sort((a, b) => b.effective_occupancy - a.effective_occupancy)
    .slice(0, 5);

  return (
    <div className="space-y-5">
      <PageHeader
        title={c.hospital_name}
        subtitle={`${c.facility_type.replace(/_/g, " ")} · ${c.district} district · state as at ${fmtTime(c.generated_at)}`}
        actions={
          <Button asChild size="sm">
            <Link href="/recommendations">
              Run optimiser <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </Button>
        }
      />

      {c.data_quality_warnings.length > 0 && (
        <Card className="border-amber-500/40">
          <CardContent className="flex items-start gap-3 pt-4">
            <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-amber-400" />
            <div className="text-xs">
              <div className="font-medium text-amber-300">Data quality warnings</div>
              <ul className="mt-1 space-y-0.5 text-muted">
                {c.data_quality_warnings.map((w) => (
                  <li key={w}>• {w}</li>
                ))}
              </ul>
            </div>
          </CardContent>
        </Card>
      )}

      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <Metric
          label="Physically vacant"
          value={c.physical_vacant}
          hint={`${c.total_beds} total beds · ${c.occupied} occupied · ${c.occupancy_rate}% occupancy`}
        />
        <Metric
          label="Effective usable capacity"
          value={c.effective_capacity}
          tone="good"
          hint="Beds that could accept the next admission right now, fully staffed and equipped"
        />
        <Metric
          label="Capacity Shadow"
          value={c.capacity_shadow}
          tone="shadow"
          hint={`${c.shadow_rate}% of empty beds are not usable — see the breakdown below`}
        />
        <Metric
          label="Effective occupancy"
          value={c.effective_occupancy}
          suffix="%"
          tone={c.effective_occupancy >= 92 ? "bad" : c.effective_occupancy >= 85 ? "warn" : "good"}
          hint={`Against usable capacity, not the bed count (raw occupancy reads ${c.occupancy_rate}%)`}
        />
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        <div className="lg:col-span-2">
          <CapacityWaterfall
            physicalVacant={c.physical_vacant}
            effective={c.effective_capacity}
            shadow={c.capacity_shadow}
            blockers={c.blockers}
          />
        </div>

        <Card>
          <CardHeader>
            <CardTitle>Next 12 hours</CardTitle>
            <CardDescription>
              {forecast.data
                ? forecast.data.quality.note
                : "Loading demand projection…"}
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {h12 ? (
              <>
                <Row label="Expected admissions" value={h12.expected_admissions} />
                <Row label="Expected discharges" value={h12.expected_releases} />
                <Row
                  label="…usable after cleaning"
                  value={h12.expected_usable_releases}
                  hint="Housekeeping throughput limits how many discharged beds return to service"
                />
                <Row
                  label="Projected usable capacity"
                  value={h12.projected_effective_capacity}
                />
                <div className="flex items-center justify-between border-t border-line pt-3">
                  <span className="text-xs text-muted">Pressure risk</span>
                  <Badge tone={toneForLevel(h12.risk)}>
                    {h12.risk} · {h12.hours_of_headroom}h headroom
                  </Badge>
                </div>
                <Button asChild variant="outline" size="sm" className="w-full">
                  <Link href="/forecast">Open full forecast</Link>
                </Button>
              </>
            ) : (
              <LoadingPanel rows={1} />
            )}
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Where the pressure is</CardTitle>
          <CardDescription>
            Wards ranked by effective occupancy — how full they are against capacity they
            can actually use.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div className="overflow-x-auto">
            <table className="w-full min-w-[720px] text-left text-xs">
              <thead className="text-[10px] uppercase tracking-widest text-muted">
                <tr className="border-b border-line">
                  <th className="pb-2 font-medium">Ward</th>
                  <th className="pb-2 text-right font-medium">Beds</th>
                  <th className="pb-2 text-right font-medium">Occupied</th>
                  <th className="pb-2 text-right font-medium">Vacant</th>
                  <th className="pb-2 text-right font-medium">Usable</th>
                  <th className="pb-2 text-right font-medium">Shadow</th>
                  <th className="pb-2 text-right font-medium">Eff. occupancy</th>
                  <th className="pb-2 pl-4 font-medium">Binding constraint</th>
                </tr>
              </thead>
              <tbody>
                {bottlenecks.map((w) => {
                  const top = [...w.blockers]
                    .filter((b) => b.count > 0)
                    .sort((a, b) => b.count - a.count)[0];
                  return (
                    <tr key={w.ward_id} className="border-b border-line/60 last:border-0">
                      <td className="py-2 font-medium text-fg">{w.ward_name}</td>
                      <td className="tabular py-2 text-right">{w.bed_capacity}</td>
                      <td className="tabular py-2 text-right">{w.occupied}</td>
                      <td className="tabular py-2 text-right">{w.physical_vacant}</td>
                      <td className="tabular py-2 text-right font-semibold text-emerald-300">
                        {w.effective_capacity}
                      </td>
                      <td className="tabular py-2 text-right font-semibold text-violet-300">
                        {w.capacity_shadow}
                      </td>
                      <td className="tabular py-2 text-right">{w.effective_occupancy}%</td>
                      <td className="py-2 pl-4 text-muted">
                        {top ? `${top.label} (${top.count})` : "—"}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          <Button asChild variant="ghost" size="sm" className="mt-3">
            <Link href="/capacity">
              All wards and bed-level detail <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </Button>
        </CardContent>
      </Card>
    </div>
  );
}

function Row({
  label,
  value,
  hint,
}: {
  label: string;
  value: number;
  hint?: string;
}) {
  return (
    <div>
      <div className="flex items-center justify-between text-xs">
        <span className="text-muted">{label}</span>
        <span className="tabular font-semibold text-fg">{value}</span>
      </div>
      {hint && <p className="mt-0.5 text-[10px] leading-snug text-muted/70">{hint}</p>}
    </div>
  );
}
