"use client";

import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import type { BlockerBreakdown } from "@/lib/types";

const BLOCKER_COLOURS: Record<string, string> = {
  CLEANING: "bg-sky-500",
  STAFFING: "bg-amber-500",
  OXYGEN: "bg-violet-500",
  EQUIPMENT: "bg-fuchsia-500",
  MAINTENANCE: "bg-rose-500",
  ADMIN_HOLD: "bg-orange-500",
  ISOLATION_RESERVE: "bg-teal-500",
};

/**
 * The single most important picture in the product: how a physically empty bed
 * count is eaten away by operational blockers to leave the capacity you can
 * actually use. Every segment is proportional to real bed counts.
 */
export function CapacityWaterfall({
  physicalVacant,
  effective,
  shadow,
  blockers,
}: {
  physicalVacant: number;
  effective: number;
  shadow: number;
  blockers: BlockerBreakdown[];
}) {
  const active = blockers.filter((b) => b.count > 0);
  const pct = (n: number) => (physicalVacant ? (n / physicalVacant) * 100 : 0);

  return (
    <Card>
      <CardHeader>
        <CardTitle>Capacity Shadow — where the empty beds go</CardTitle>
        <CardDescription>
          {physicalVacant} beds are physically empty. {shadow} of them cannot accept the next
          admission right now. Each segment is charged to exactly one blocker, so the
          breakdown always reconciles.
        </CardDescription>
      </CardHeader>
      <CardContent>
        <div className="flex h-10 w-full overflow-hidden rounded-lg border border-line">
          <div
            className="flex items-center justify-center bg-emerald-500/90 text-xs font-semibold text-[#04120c]"
            style={{ width: `${pct(effective)}%` }}
            title={`${effective} usable beds`}
          >
            {effective > 0 && `${effective} usable`}
          </div>
          {active.map((b) => (
            <div
              key={b.blocker}
              className={`${BLOCKER_COLOURS[b.blocker] ?? "bg-slate-500"} flex items-center justify-center text-xs font-semibold text-black/80`}
              style={{ width: `${pct(b.count)}%` }}
              title={`${b.count} × ${b.label}`}
            >
              {b.count >= 4 ? b.count : ""}
            </div>
          ))}
        </div>

        <div className="mt-4 grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
          <div className="flex items-center gap-2 text-xs">
            <span className="h-3 w-3 rounded-sm bg-emerald-500" />
            <span className="text-fg">Effective usable</span>
            <span className="tabular ml-auto font-semibold text-emerald-300">{effective}</span>
          </div>
          {active.map((b) => (
            <div key={b.blocker} className="flex items-center gap-2 text-xs">
              <span
                className={`h-3 w-3 rounded-sm ${BLOCKER_COLOURS[b.blocker] ?? "bg-slate-500"}`}
              />
              <span className="text-muted">{b.label}</span>
              {!b.actionable && (
                <span className="text-[10px] uppercase tracking-wide text-rose-400">
                  no action
                </span>
              )}
              <span className="tabular ml-auto font-semibold text-fg">{b.count}</span>
            </div>
          ))}
        </div>

        <div className="mt-4 flex items-center justify-between border-t border-line pt-3 text-xs">
          <span className="text-muted">Physically vacant</span>
          <span className="tabular font-semibold">{physicalVacant}</span>
        </div>
        <div className="flex items-center justify-between text-xs">
          <span className="text-muted">− Capacity Shadow</span>
          <span className="tabular font-semibold text-violet-300">−{shadow}</span>
        </div>
        <div className="flex items-center justify-between border-t border-line pt-2 text-sm">
          <span className="font-medium">= Effective usable capacity</span>
          <span className="tabular font-semibold text-emerald-300">{effective}</span>
        </div>
      </CardContent>
    </Card>
  );
}
