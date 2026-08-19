"use client";

import * as React from "react";

import { CapacityWaterfall } from "@/components/domain/capacity-waterfall";
import { EmptyPanel, ErrorPanel, LoadingPanel, PageHeader } from "@/components/domain/states";
import { useSession } from "@/components/session-provider";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { api } from "@/lib/api";
import type { Bed } from "@/lib/types";
import { useAsync } from "@/lib/use-async";
import { cn } from "@/lib/utils";

const BED_TONE: Record<string, string> = {
  OCCUPIED: "bg-slate-600 border-slate-500",
  AVAILABLE: "bg-emerald-500 border-emerald-400",
  CLEANING: "bg-sky-500 border-sky-400",
  MAINTENANCE: "bg-rose-500 border-rose-400",
  RESERVED: "bg-orange-500 border-orange-400",
  ISOLATION_RESERVED: "bg-teal-500 border-teal-400",
};

// A bed can be AVAILABLE but still unusable: the derived blocker wins the colour,
// because that is the whole point of the product.
const BLOCKER_TONE: Record<string, string> = {
  STAFFING: "bg-amber-500 border-amber-400",
  OXYGEN: "bg-violet-500 border-violet-400",
  EQUIPMENT: "bg-fuchsia-500 border-fuchsia-400",
};

export default function CapacityPage() {
  const { hospitalId } = useSession();
  const [wardId, setWardId] = React.useState<string>("");

  const capacity = useAsync(() => api.capacity(hospitalId), [hospitalId]);
  const resources = useAsync(() => api.resources(hospitalId), [hospitalId]);

  const wards = capacity.data?.wards ?? [];
  const selected = wardId || wards[0]?.ward_id || "";
  const beds = useAsync(() => (selected ? api.wardBeds(selected) : Promise.resolve([])), [selected]);

  if (capacity.loading) return <LoadingPanel rows={4} />;
  if (capacity.error) return <ErrorPanel message={capacity.error} onRetry={capacity.reload} />;
  if (!capacity.data) return null;

  const c = capacity.data;
  const ward = wards.find((w) => w.ward_id === selected);
  const spares = (resources.data ?? []).filter((r) => !r.ward_id);

  return (
    <div className="space-y-5">
      <PageHeader
        title="Capacity & Beds"
        subtitle="Every derived number traces back to raw ward state. Select a ward to see bed-by-bed status and the exact reason each bed is or is not usable."
      />

      <CapacityWaterfall
        physicalVacant={c.physical_vacant}
        effective={c.effective_capacity}
        shadow={c.capacity_shadow}
        blockers={c.blockers}
      />

      <Card>
        <CardHeader>
          <CardTitle>All wards</CardTitle>
          <CardDescription>
            Staffed capacity is the sanctioned nurse:bed ratio applied to the nurses
            actually on shift — it is often the real ceiling, not the bed count.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div className="overflow-x-auto">
            <table className="w-full min-w-[900px] text-left text-xs">
              <thead className="text-[10px] uppercase tracking-widest text-muted">
                <tr className="border-b border-line">
                  <th className="pb-2 font-medium">Ward</th>
                  <th className="pb-2 text-right font-medium">Beds</th>
                  <th className="pb-2 text-right font-medium">Occ.</th>
                  <th className="pb-2 text-right font-medium">Vacant</th>
                  <th className="pb-2 text-right font-medium">Usable</th>
                  <th className="pb-2 text-right font-medium">Shadow</th>
                  <th className="pb-2 text-right font-medium">Staffed for</th>
                  <th className="pb-2 text-right font-medium">Nurses</th>
                  <th className="pb-2 text-right font-medium">O₂ free</th>
                  <th className="pb-2 text-right font-medium">Reserve</th>
                </tr>
              </thead>
              <tbody>
                {wards.map((w) => (
                  <tr
                    key={w.ward_id}
                    onClick={() => setWardId(w.ward_id)}
                    className={cn(
                      "cursor-pointer border-b border-line/60 last:border-0 hover:bg-panel2",
                      w.ward_id === selected && "bg-accent/5",
                    )}
                  >
                    <td className="py-2 font-medium text-fg">
                      {w.ward_name}
                      <span className="ml-2 text-[10px] text-muted">
                        {w.specialty.replace(/_/g, " ")}
                      </span>
                    </td>
                    <td className="tabular py-2 text-right">{w.bed_capacity}</td>
                    <td className="tabular py-2 text-right">{w.occupied}</td>
                    <td className="tabular py-2 text-right">{w.physical_vacant}</td>
                    <td className="tabular py-2 text-right font-semibold text-emerald-300">
                      {w.effective_capacity}
                    </td>
                    <td className="tabular py-2 text-right font-semibold text-violet-300">
                      {w.capacity_shadow}
                    </td>
                    <td className="tabular py-2 text-right">{w.staffed_bed_capacity}</td>
                    <td
                      className={cn(
                        "tabular py-2 text-right",
                        w.nurses_available < w.nurses_required && "text-amber-300",
                      )}
                    >
                      {w.nurses_available}/{w.nurses_required}
                    </td>
                    <td className="tabular py-2 text-right">
                      {w.oxygen_points_total ? `${w.oxygen_points_free}/${w.oxygen_points_total}` : "—"}
                    </td>
                    <td className="tabular py-2 text-right">{w.protected_reserve || "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </CardContent>
      </Card>

      <div className="grid gap-4 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle>{ward ? ward.ward_name : "Ward"} — bed board</CardTitle>
            <CardDescription>
              Hover any bed for its recorded state and derived blocker. A bed can be marked
              available by the ward and still not be usable.
            </CardDescription>
          </CardHeader>
          <CardContent>
            {beds.loading && <LoadingPanel rows={1} />}
            {beds.error && <ErrorPanel message={beds.error} onRetry={beds.reload} />}
            {beds.data && beds.data.length === 0 && (
              <EmptyPanel title="No beds recorded for this ward" />
            )}
            {beds.data && beds.data.length > 0 && (
              <>
                <div className="flex flex-wrap gap-1.5">
                  {beds.data.map((b) => (
                    <BedChip key={b.id} bed={b} />
                  ))}
                </div>
                <div className="mt-4 flex flex-wrap gap-3 border-t border-line pt-3 text-[10px] text-muted">
                  <Legend colour="bg-slate-600" label="Occupied" />
                  <Legend colour="bg-emerald-500" label="Usable now" />
                  <Legend colour="bg-sky-500" label="Cleaning" />
                  <Legend colour="bg-amber-500" label="Unstaffed" />
                  <Legend colour="bg-violet-500" label="No oxygen point" />
                  <Legend colour="bg-fuchsia-500" label="No monitor" />
                  <Legend colour="bg-rose-500" label="Maintenance" />
                  <Legend colour="bg-orange-500" label="Admin hold" />
                  <Legend colour="bg-teal-500" label="Isolation reserve" />
                </div>
              </>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Hospital spare pools</CardTitle>
            <CardDescription>
              These are the levers the optimiser is allowed to pull. They bound every
              recommendation it can make.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-2">
            {resources.loading && <LoadingPanel rows={1} />}
            {spares.map((r) => (
              <div key={r.id} className="flex items-center justify-between text-xs">
                <span className="text-muted">{r.type.replace(/_/g, " ").toLowerCase()}</span>
                <span className="tabular font-semibold">
                  {r.available_qty}
                  <span className="text-muted"> / {r.total_qty} {r.unit}</span>
                </span>
              </div>
            ))}
            {!resources.loading && spares.length === 0 && (
              <p className="text-xs text-muted">No hospital-level spare pools recorded.</p>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}

function BedChip({ bed }: { bed: Bed }) {
  const tone =
    (bed.blocker && BLOCKER_TONE[bed.blocker]) ||
    BED_TONE[bed.state] ||
    "bg-slate-700 border-slate-600";
  const title = bed.blocker
    ? `${bed.code} · ${bed.state} · ${bed.blocker_label}: ${bed.detail}`
    : `${bed.code} · ${bed.state}${bed.state === "AVAILABLE" ? " · usable now" : ""}`;

  return (
    <div
      title={title}
      className={cn(
        "flex h-7 w-9 items-center justify-center rounded border text-[9px] font-medium text-black/70",
        tone,
      )}
    >
      {bed.code.replace("B", "")}
    </div>
  );
}

function Legend({ colour, label }: { colour: string; label: string }) {
  return (
    <span className="flex items-center gap-1.5">
      <span className={cn("h-2.5 w-2.5 rounded-sm", colour)} />
      {label}
    </span>
  );
}
