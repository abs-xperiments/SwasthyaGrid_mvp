import * as React from "react";

import { Card } from "@/components/ui/card";
import { cn } from "@/lib/utils";

export function Metric({
  label,
  value,
  suffix,
  hint,
  tone = "default",
  className,
  onClick,
}: {
  label: string;
  value: number | string;
  suffix?: string;
  hint?: React.ReactNode;
  tone?: "default" | "good" | "warn" | "bad" | "shadow";
  className?: string;
  onClick?: () => void;
}) {
  const toneRing = {
    default: "border-line",
    good: "border-emerald-500/40",
    warn: "border-amber-500/40",
    bad: "border-rose-500/40",
    shadow: "border-violet-500/50",
  }[tone];

  const toneText = {
    default: "text-fg",
    good: "text-emerald-300",
    warn: "text-amber-300",
    bad: "text-rose-300",
    shadow: "text-violet-300",
  }[tone];

  return (
    <Card
      onClick={onClick}
      className={cn(
        toneRing,
        onClick && "cursor-pointer transition-colors hover:bg-panel2",
        "px-5 py-4",
        className,
      )}
    >
      <div className="text-[11px] uppercase tracking-widest text-muted">{label}</div>
      <div className={cn("tabular mt-2 text-4xl font-semibold leading-none", toneText)}>
        {value}
        {suffix && <span className="ml-1 text-base font-normal text-muted">{suffix}</span>}
      </div>
      {hint && <div className="mt-2 text-[11px] leading-relaxed text-muted">{hint}</div>}
    </Card>
  );
}
