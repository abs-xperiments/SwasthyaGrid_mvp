"use client";

import { ArrowRight } from "lucide-react";
import * as React from "react";

import { DistrictMap } from "@/components/domain/district-map";
import { EmptyPanel, ErrorPanel, LoadingPanel, PageHeader } from "@/components/domain/states";
import { useSession } from "@/components/session-provider";
import { Badge, toneForLevel } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { api } from "@/lib/api";
import { useAsync } from "@/lib/use-async";
import { cn } from "@/lib/utils";

export default function DistrictPage() {
  const { district } = useSession();
  const [selected, setSelected] = React.useState<string | null>(null);
  const overview = useAsync(() => api.district(district, 1.25), [district]);

  if (overview.loading) return <LoadingPanel rows={3} />;
  if (overview.error) return <ErrorPanel message={overview.error} onRetry={overview.reload} />;
  if (!overview.data) return null;

  const d = overview.data;
  const pressured = [...d.hospitals].sort((a, b) => b.effective_occupancy - a.effective_occupancy)[0];
  const spare = [...d.hospitals].sort((a, b) => b.assignable_capacity - a.assignable_capacity)[0];

  return (
    <div className="space-y-5">
      <PageHeader
        title={`${d.district} district network`}
        subtitle="Comparing facilities on usable capacity rather than empty beds. Load balancing is proposed for human decision only — the platform never moves a patient."
      />

      <div className="grid gap-3 sm:grid-cols-3">
        <Card className="px-5 py-4">
          <div className="text-[11px] uppercase tracking-widest text-muted">District beds</div>
          <div className="tabular mt-2 text-3xl font-semibold">{d.total_beds}</div>
        </Card>
        <Card className="px-5 py-4">
          <div className="text-[11px] uppercase tracking-widest text-muted">
            Usable capacity
          </div>
          <div className="tabular mt-2 text-3xl font-semibold text-emerald-300">
            {d.total_effective_capacity}
          </div>
        </Card>
        <Card className="px-5 py-4">
          <div className="text-[11px] uppercase tracking-widest text-muted">
            District Capacity Shadow
          </div>
          <div className="tabular mt-2 text-3xl font-semibold text-violet-300">
            {d.total_capacity_shadow}
          </div>
        </Card>
      </div>

      {pressured && spare && pressured.hospital_id !== spare.hospital_id && (
        <Card className="border-amber-500/40">
          <CardContent className="flex flex-wrap items-center gap-3 pt-4 text-xs">
            <Badge tone="bad">{pressured.pressure}</Badge>
            <span className="font-medium text-fg">{pressured.hospital_name}</span>
            <span className="text-muted">
              at {pressured.effective_occupancy}% effective occupancy with{" "}
              {pressured.effective_capacity} usable beds
            </span>
            <ArrowRight className="h-3.5 w-3.5 text-muted" />
            <Badge tone="good">{spare.pressure}</Badge>
            <span className="font-medium text-fg">{spare.hospital_name}</span>
            <span className="text-muted">
              holds {spare.assignable_capacity} assignable beds
            </span>
          </CardContent>
        </Card>
      )}

      <DistrictMap hospitals={d.hospitals} selectedId={selected} onSelect={setSelected} />

      <Card>
        <CardHeader>
          <CardTitle>Facility comparison</CardTitle>
          <CardDescription>
            Assignable capacity excludes each facility&apos;s protected emergency and
            critical-care reserve.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div className="overflow-x-auto">
            <table className="w-full min-w-[900px] text-left text-xs">
              <thead className="text-[10px] uppercase tracking-widest text-muted">
                <tr className="border-b border-line">
                  <th className="pb-2 font-medium">Facility</th>
                  <th className="pb-2 text-right font-medium">Beds</th>
                  <th className="pb-2 text-right font-medium">Occupied</th>
                  <th className="pb-2 text-right font-medium">Vacant</th>
                  <th className="pb-2 text-right font-medium">Usable</th>
                  <th className="pb-2 text-right font-medium">Shadow</th>
                  <th className="pb-2 text-right font-medium">Assignable</th>
                  <th className="pb-2 text-right font-medium">Critical</th>
                  <th className="pb-2 text-right font-medium">Eff. occ.</th>
                  <th className="pb-2 pl-3 font-medium">Pressure</th>
                </tr>
              </thead>
              <tbody>
                {d.hospitals.map((h) => (
                  <tr
                    key={h.hospital_id}
                    onClick={() => setSelected(h.hospital_id)}
                    className={cn(
                      "cursor-pointer border-b border-line/60 last:border-0 hover:bg-panel2",
                      selected === h.hospital_id && "bg-accent/5",
                    )}
                  >
                    <td className="py-2 font-medium text-fg">
                      {h.hospital_name}
                      {h.is_primary && (
                        <span className="ml-2 text-[10px] text-accent">PRIMARY</span>
                      )}
                    </td>
                    <td className="tabular py-2 text-right">{h.total_beds}</td>
                    <td className="tabular py-2 text-right">{h.occupied}</td>
                    <td className="tabular py-2 text-right">{h.physical_vacant}</td>
                    <td className="tabular py-2 text-right font-semibold text-emerald-300">
                      {h.effective_capacity}
                    </td>
                    <td className="tabular py-2 text-right font-semibold text-violet-300">
                      {h.capacity_shadow}
                    </td>
                    <td className="tabular py-2 text-right">{h.assignable_capacity}</td>
                    <td className="tabular py-2 text-right">{h.critical_capacity}</td>
                    <td className="tabular py-2 text-right">{h.effective_occupancy}%</td>
                    <td className="py-2 pl-3">
                      <Badge tone={toneForLevel(h.pressure)}>{h.pressure}</Badge>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Transfer reviews for district decision</CardTitle>
          <CardDescription>
            Each item states the capability match and the constraints checked. A referral
            still requires clinician and district-officer authorisation.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-3">
          {d.transfer_candidates.length === 0 && (
            <EmptyPanel
              title="No transfer reviews raised"
              hint="Every facility can currently absorb its own forecast demand."
            />
          )}
          {d.transfer_candidates.map((c) => (
            <div key={c.id} className="rounded-lg border border-line bg-panel2/50 p-4">
              <div className="flex flex-wrap items-center gap-2">
                <Badge tone={c.acuity_class === "CRITICAL" ? "bad" : "warn"}>
                  {c.acuity_class}
                </Badge>
                <span className="text-sm font-medium text-fg">
                  {c.source_hospital_name} → {c.target_hospital_name}
                </span>
                <span className="tabular text-xs text-muted">{c.distance_km} km</span>
                <span className="ml-auto text-xs text-muted">
                  {c.patients_under_review} patient
                  {c.patients_under_review === 1 ? "" : "s"} under review
                </span>
              </div>
              <p className="mt-2 text-[11px] leading-relaxed text-muted">{c.review_reason}</p>
              <ul className="mt-2 space-y-0.5 text-[11px] text-muted">
                {c.constraints_satisfied.map((s) => (
                  <li key={s}>✓ {s}</li>
                ))}
              </ul>
            </div>
          ))}
        </CardContent>
      </Card>
    </div>
  );
}
