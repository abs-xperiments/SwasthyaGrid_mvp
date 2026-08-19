"use client";

import { Check, ChevronDown, ChevronUp, X } from "lucide-react";
import * as React from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import type { Recommendation } from "@/lib/types";

const STATUS_TONE = {
  PENDING: "info",
  APPROVED: "good",
  REJECTED: "bad",
  SUPERSEDED: "neutral",
} as const;

export function RecommendationCard({
  rec,
  canApprove,
  onDecide,
  busy,
}: {
  rec: Recommendation;
  canApprove: boolean;
  onDecide: (id: string, decision: "approve" | "reject", note: string) => Promise<void>;
  busy: boolean;
}) {
  const [open, setOpen] = React.useState(false);
  const [note, setNote] = React.useState("");
  const pending = rec.status === "PENDING";
  const consumed = rec.reason.resources_consumed ?? {};

  return (
    <Card className={pending ? "" : "opacity-70"}>
      <CardContent className="pt-4">
        <div className="flex flex-wrap items-start gap-3">
          <div className="min-w-0 flex-1">
            <div className="flex flex-wrap items-center gap-2">
              <Badge tone={STATUS_TONE[rec.status]}>{rec.status}</Badge>
              <Badge tone="neutral">{rec.reason.blocker_label ?? rec.type}</Badge>
              <Badge tone="neutral">Confidence {rec.confidence}</Badge>
            </div>
            <h3 className="mt-2 text-sm font-semibold text-fg">{rec.action}</h3>
            <p className="mt-1 text-xs leading-relaxed text-muted">{rec.explanation}</p>
          </div>

          <div className="text-right">
            <div className="tabular text-2xl font-semibold text-emerald-300">
              +{rec.expected_gain_beds}
            </div>
            <div className="text-[10px] uppercase tracking-widest text-muted">
              usable beds
            </div>
          </div>
        </div>

        <button
          onClick={() => setOpen((v) => !v)}
          className="mt-3 flex items-center gap-1 text-[11px] text-accent hover:underline"
        >
          {open ? <ChevronUp className="h-3 w-3" /> : <ChevronDown className="h-3 w-3" />}
          {open ? "Hide" : "Show"} constraint reasoning and affected beds
        </button>

        {open && (
          <div className="mt-3 space-y-3 rounded-lg border border-line bg-panel2/60 p-3 text-[11px]">
            <div>
              <div className="mb-1 font-semibold text-fg">Constraints satisfied</div>
              <ul className="space-y-0.5 text-muted">
                {(rec.reason.constraints_satisfied ?? []).map((c) => (
                  <li key={c}>• {c}</li>
                ))}
              </ul>
            </div>

            {(rec.reason.binding_constraints ?? []).length > 0 && (
              <div>
                <div className="mb-1 font-semibold text-amber-300">
                  What limited a larger action
                </div>
                <ul className="space-y-0.5 text-muted">
                  {(rec.reason.binding_constraints ?? []).map((c) => (
                    <li key={c}>• {c}</li>
                  ))}
                </ul>
              </div>
            )}

            <div className="grid gap-3 sm:grid-cols-2">
              <div>
                <div className="mb-1 font-semibold text-fg">Resources consumed</div>
                <ul className="text-muted">
                  {Object.entries(consumed)
                    .filter(([, v]) => v > 0)
                    .map(([k, v]) => (
                      <li key={k}>
                        • {k.replace(/_/g, " ")}: {v}
                      </li>
                    ))}
                </ul>
              </div>
              <div>
                <div className="mb-1 font-semibold text-fg">Affected beds</div>
                <div className="font-mono text-[10px] leading-relaxed text-muted">
                  {(rec.reason.bed_ids ?? []).map((b) => b.split("-").slice(-1)[0]).join(", ") ||
                    "—"}
                </div>
              </div>
            </div>

            <div className="border-t border-line pt-2 text-[10px] text-muted">
              Solved by {rec.reason.solver} ({rec.reason.solver_status}). Scenario:{" "}
              {rec.scenario}. This is a recommendation for human decision, not an
              instruction, and nothing has been executed.
            </div>
          </div>
        )}

        {pending && (
          <div className="mt-3 flex flex-wrap items-center gap-2 border-t border-line pt-3">
            <input
              value={note}
              onChange={(e) => setNote(e.target.value)}
              placeholder="Decision note (recorded in audit trail)"
              className="min-w-[200px] flex-1 rounded-lg border border-line bg-panel2 px-3 py-1.5 text-xs outline-none focus:ring-2 focus:ring-accent/50"
            />
            <Button
              size="sm"
              variant="approve"
              disabled={!canApprove || busy}
              onClick={() => onDecide(rec.id, "approve", note)}
            >
              <Check className="h-3.5 w-3.5" />
              Approve
            </Button>
            <Button
              size="sm"
              variant="outline"
              disabled={!canApprove || busy}
              onClick={() => onDecide(rec.id, "reject", note)}
            >
              <X className="h-3.5 w-3.5" />
              Reject
            </Button>
            {!canApprove && (
              <span className="text-[11px] text-amber-300">
                Your role cannot approve operational actions.
              </span>
            )}
          </div>
        )}
      </CardContent>
    </Card>
  );
}
