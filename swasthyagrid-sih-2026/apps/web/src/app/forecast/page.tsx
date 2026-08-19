"use client";

import * as React from "react";
import {
  Area,
  CartesianGrid,
  ComposedChart,
  Legend,
  Line,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { ErrorPanel, LoadingPanel, PageHeader } from "@/components/domain/states";
import { useSession } from "@/components/session-provider";
import { Badge, toneForLevel } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { api } from "@/lib/api";
import { useAsync } from "@/lib/use-async";
import { fmtClock } from "@/lib/utils";

export default function ForecastPage() {
  const { hospitalId } = useSession();
  const forecast = useAsync(() => api.forecast(hospitalId), [hospitalId]);

  if (forecast.loading) return <LoadingPanel rows={3} />;
  if (forecast.error) return <ErrorPanel message={forecast.error} onRetry={forecast.reload} />;
  if (!forecast.data) return null;

  const f = forecast.data;
  const nowIso = f.series.find((p) => !p.is_actual)?.timestamp;

  const chart = f.series.map((p) => ({
    t: fmtClock(p.timestamp),
    actual: p.is_actual ? p.arrivals : null,
    projected: p.is_actual ? null : p.arrivals,
    admissions: p.admissions,
  }));

  return (
    <div className="space-y-5">
      <PageHeader
        title="Demand & capacity forecast"
        subtitle="Forecasts operational pressure, not clinical outcomes. Predictions are always shown with their horizon and model quality — never as certainty."
      />

      <Card>
        <CardHeader>
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <CardTitle>Emergency arrivals — 72h actual, 48h projected</CardTitle>
              <CardDescription>{f.quality.note}</CardDescription>
            </div>
            <div className="flex gap-2">
              <Badge tone="info">Model: {f.quality.selected_model.replace(/_/g, " ")}</Badge>
              <Badge tone={toneForLevel(f.quality.quality === "HIGH" ? "LOW" : "MODERATE")}>
                Quality: {f.quality.quality}
              </Badge>
            </div>
          </div>
        </CardHeader>
        <CardContent>
          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <ComposedChart data={chart} margin={{ top: 5, right: 10, bottom: 0, left: -20 }}>
                <CartesianGrid stroke="#1e2b45" vertical={false} />
                <XAxis
                  dataKey="t"
                  tick={{ fill: "#8ea0c4", fontSize: 10 }}
                  interval={11}
                  stroke="#1e2b45"
                />
                <YAxis tick={{ fill: "#8ea0c4", fontSize: 10 }} stroke="#1e2b45" />
                <Tooltip
                  contentStyle={{
                    background: "#0e1524",
                    border: "1px solid #1e2b45",
                    borderRadius: 8,
                    fontSize: 12,
                  }}
                  labelStyle={{ color: "#e8eefc" }}
                />
                <Legend wrapperStyle={{ fontSize: 11, color: "#8ea0c4" }} />
                {nowIso && (
                  <ReferenceLine
                    x={fmtClock(nowIso)}
                    stroke="#38bdf8"
                    strokeDasharray="4 4"
                    label={{ value: "now", fill: "#38bdf8", fontSize: 10, position: "top" }}
                  />
                )}
                <Area
                  type="monotone"
                  dataKey="actual"
                  name="Observed arrivals"
                  stroke="#38bdf8"
                  fill="#38bdf8"
                  fillOpacity={0.15}
                  connectNulls={false}
                  dot={false}
                />
                <Line
                  type="monotone"
                  dataKey="projected"
                  name="Projected arrivals"
                  stroke="#a78bfa"
                  strokeDasharray="5 4"
                  strokeWidth={2}
                  connectNulls={false}
                  dot={false}
                />
              </ComposedChart>
            </ResponsiveContainer>
          </div>

          <p className="mt-3 rounded-lg border border-line bg-panel2/50 px-3 py-2 text-[11px] leading-relaxed text-muted">
            The dashed line is a projection, not a measurement. Validated on{" "}
            {f.quality.validation_hours}h of held-out history from{" "}
            {f.quality.history_hours}h total; baseline MAE {f.quality.baseline_mae}
            {f.quality.learned_mae !== null && `, learned-model MAE ${f.quality.learned_mae}`}.
            A learned model is only used when it demonstrably beats the seasonal baseline.
          </p>
        </CardContent>
      </Card>

      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        {f.horizons.map((h) => (
          <Card key={h.horizon_hours}>
            <CardContent className="pt-4">
              <div className="flex items-center justify-between">
                <span className="text-[11px] uppercase tracking-widest text-muted">
                  +{h.horizon_hours} hours
                </span>
                <Badge tone={toneForLevel(h.risk)}>{h.risk}</Badge>
              </div>
              <div className="tabular mt-3 text-3xl font-semibold text-fg">
                {h.projected_effective_capacity}
              </div>
              <div className="text-[11px] text-muted">projected usable beds</div>

              <div className="mt-3 space-y-1 border-t border-line pt-3 text-[11px]">
                <Row label="Expected admissions" value={h.expected_admissions} />
                <Row label="Expected discharges" value={h.expected_releases} />
                <Row
                  label="Usable after cleaning"
                  value={h.expected_usable_releases}
                  warn={h.expected_usable_releases < h.expected_releases}
                />
                <Row label="Hours of headroom" value={h.hours_of_headroom} />
                {h.projected_shortfall > 0 && (
                  <Row label="Projected shortfall" value={h.projected_shortfall} warn />
                )}
              </div>
            </CardContent>
          </Card>
        ))}
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Expected bed releases in the next 12 hours, by ward</CardTitle>
          <CardDescription>
            Derived from recorded expected discharge times. A released bed enters the
            Capacity Shadow as a cleaning blocker before it becomes usable again.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
            {Object.entries(f.releases_by_ward)
              .sort((a, b) => b[1] - a[1])
              .map(([ward, n]) => (
                <div key={ward} className="flex items-center justify-between text-xs">
                  <span className="text-muted">{ward}</span>
                  <span className="tabular font-semibold text-fg">{n}</span>
                </div>
              ))}
          </div>
        </CardContent>
      </Card>
    </div>
  );
}

function Row({ label, value, warn }: { label: string; value: number; warn?: boolean }) {
  return (
    <div className="flex items-center justify-between">
      <span className="text-muted">{label}</span>
      <span className={`tabular font-semibold ${warn ? "text-amber-300" : "text-fg"}`}>
        {value}
      </span>
    </div>
  );
}
