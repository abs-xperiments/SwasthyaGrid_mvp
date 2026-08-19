"use client";

import * as React from "react";

import { EmptyPanel, ErrorPanel, LoadingPanel, PageHeader } from "@/components/domain/states";
import { useSession } from "@/components/session-provider";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent } from "@/components/ui/card";
import { api } from "@/lib/api";
import type { AuditEvent } from "@/lib/types";
import { useAsync } from "@/lib/use-async";
import { fmtTime } from "@/lib/utils";

const ACTION_TONE: Record<string, "good" | "bad" | "info"> = {
  RECOMMENDATION_APPROVED: "good",
  RECOMMENDATION_REJECTED: "bad",
  OPTIMISATION_RUN: "info",
};

export default function AuditPage() {
  const { hospitalId } = useSession();
  const audit = useAsync(() => api.audit(hospitalId, 100), [hospitalId]);

  if (audit.loading) return <LoadingPanel rows={4} />;
  if (audit.error) return <ErrorPanel message={audit.error} onRetry={audit.reload} />;

  const events = audit.data ?? [];

  return (
    <div className="space-y-5">
      <PageHeader
        title="Audit trail"
        subtitle="Append-only record of every optimisation run and every human decision, with the hospital state before and after. There is no endpoint in this system that edits or deletes an audit event."
      />

      {events.length === 0 && (
        <EmptyPanel
          title="No audit events yet"
          hint="Run the optimiser and decide on a recommendation — both are recorded here."
        />
      )}

      <div className="space-y-2">
        {events.map((e) => (
          <AuditRow key={e.id} event={e} />
        ))}
      </div>
    </div>
  );
}

function AuditRow({ event }: { event: AuditEvent }) {
  const [open, setOpen] = React.useState(false);
  const gain = event.after_state?.actual_gain_beds as number | undefined;

  return (
    <Card>
      <CardContent className="pt-4">
        <div className="flex flex-wrap items-center gap-3">
          <Badge tone={ACTION_TONE[event.action] ?? "neutral"}>
            {event.action.replace(/_/g, " ")}
          </Badge>
          <span className="text-xs font-medium text-fg">{event.actor}</span>
          <span className="text-[11px] text-muted">{event.actor_role}</span>
          <span className="font-mono text-[10px] text-muted">{event.entity_id}</span>
          {typeof gain === "number" && gain !== 0 && (
            <Badge tone={gain > 0 ? "good" : "warn"}>
              effective capacity {gain > 0 ? "+" : ""}
              {gain} beds
            </Badge>
          )}
          <span className="tabular ml-auto text-[11px] text-muted">
            {fmtTime(event.timestamp)}
          </span>
        </div>

        {(event.before_state || event.after_state) && (
          <>
            <button
              onClick={() => setOpen((v) => !v)}
              className="mt-2 text-[11px] text-accent hover:underline"
            >
              {open ? "Hide" : "Show"} before / after state
            </button>
            {open && (
              <div className="mt-2 grid gap-3 sm:grid-cols-2">
                <StatePanel title="Before" data={event.before_state} />
                <StatePanel title="After" data={event.after_state} />
              </div>
            )}
          </>
        )}
      </CardContent>
    </Card>
  );
}

function StatePanel({
  title,
  data,
}: {
  title: string;
  data: Record<string, unknown> | null;
}) {
  return (
    <div className="rounded-lg border border-line bg-panel2/50 p-3">
      <div className="mb-1 text-[10px] uppercase tracking-widest text-muted">{title}</div>
      <pre className="overflow-x-auto text-[10px] leading-relaxed text-muted">
        {data ? JSON.stringify(data, null, 2) : "—"}
      </pre>
    </div>
  );
}
