"use client";

import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import type { DistrictHospital } from "@/lib/types";
import { cn } from "@/lib/utils";

const PRESSURE_FILL: Record<string, string> = {
  NORMAL: "fill-emerald-500",
  ELEVATED: "fill-sky-500",
  HIGH: "fill-amber-500",
  CRITICAL: "fill-rose-500",
};

/**
 * Deliberately a self-contained SVG rather than a Leaflet/OSM tile map: the demo
 * must not depend on internet access for tiles, and geographic detail adds nothing
 * to the operational question of which facility can absorb load. Positions are the
 * real coordinates, linearly projected into the viewport.
 */
export function DistrictMap({
  hospitals,
  selectedId,
  onSelect,
}: {
  hospitals: DistrictHospital[];
  selectedId: string | null;
  onSelect: (id: string) => void;
}) {
  if (hospitals.length === 0) return null;

  const lats = hospitals.map((h) => h.latitude);
  const lons = hospitals.map((h) => h.longitude);
  const pad = 0.06;
  const minLat = Math.min(...lats) - pad;
  const maxLat = Math.max(...lats) + pad;
  const minLon = Math.min(...lons) - pad;
  const maxLon = Math.max(...lons) + pad;

  const W = 800;
  const H = 380;
  const x = (lon: number) => ((lon - minLon) / (maxLon - minLon)) * W;
  const y = (lat: number) => H - ((lat - minLat) / (maxLat - minLat)) * H;

  // Radius scales with total beds so facility size is readable at a glance.
  const maxBeds = Math.max(...hospitals.map((h) => h.total_beds));
  const r = (beds: number) => 12 + (beds / maxBeds) * 20;

  return (
    <Card>
      <CardHeader>
        <CardTitle>Ranipet district network</CardTitle>
        <CardDescription>
          Facilities positioned by real coordinates. Circle size is bed count; colour is
          operational pressure measured against usable capacity.
        </CardDescription>
      </CardHeader>
      <CardContent>
        <svg viewBox={`0 0 ${W} ${H}`} className="h-auto w-full" role="img">
          <defs>
            <pattern id="grid" width="40" height="40" patternUnits="userSpaceOnUse">
              <path d="M 40 0 L 0 0 0 40" fill="none" stroke="#1e2b45" strokeWidth="1" />
            </pattern>
          </defs>
          <rect width={W} height={H} fill="url(#grid)" />

          {/* Referral links from the district headquarters to every other facility. */}
          {hospitals
            .filter((h) => !h.is_primary)
            .map((h) => {
              const primary = hospitals.find((p) => p.is_primary);
              if (!primary) return null;
              return (
                <line
                  key={`link-${h.hospital_id}`}
                  x1={x(primary.longitude)}
                  y1={y(primary.latitude)}
                  x2={x(h.longitude)}
                  y2={y(h.latitude)}
                  stroke="#1e2b45"
                  strokeWidth="1.5"
                  strokeDasharray="4 4"
                />
              );
            })}

          {hospitals.map((h) => (
            <g
              key={h.hospital_id}
              onClick={() => onSelect(h.hospital_id)}
              className="cursor-pointer"
            >
              <circle
                cx={x(h.longitude)}
                cy={y(h.latitude)}
                r={r(h.total_beds) + (selectedId === h.hospital_id ? 6 : 0)}
                className={cn(PRESSURE_FILL[h.pressure] ?? "fill-slate-500", "opacity-25")}
              />
              <circle
                cx={x(h.longitude)}
                cy={y(h.latitude)}
                r={r(h.total_beds) / 2}
                className={PRESSURE_FILL[h.pressure] ?? "fill-slate-500"}
              />
              <text
                x={x(h.longitude)}
                y={y(h.latitude) + r(h.total_beds) + 14}
                textAnchor="middle"
                className="fill-[#e8eefc] text-[11px] font-medium"
              >
                {h.hospital_name.replace(/^Government |^Community Health Centre, /, "")}
              </text>
              <text
                x={x(h.longitude)}
                y={y(h.latitude) + r(h.total_beds) + 28}
                textAnchor="middle"
                className="fill-[#8ea0c4] text-[10px]"
              >
                {h.effective_capacity} usable · {h.effective_occupancy}%
              </text>
            </g>
          ))}
        </svg>

        <div className="mt-2 flex flex-wrap gap-3 border-t border-line pt-3 text-[10px] text-muted">
          {["NORMAL", "ELEVATED", "HIGH", "CRITICAL"].map((p) => (
            <span key={p} className="flex items-center gap-1.5">
              <span
                className={cn(
                  "h-2.5 w-2.5 rounded-full",
                  PRESSURE_FILL[p].replace("fill-", "bg-"),
                )}
              />
              {p}
            </span>
          ))}
        </div>
      </CardContent>
    </Card>
  );
}
