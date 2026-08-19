import { cva, type VariantProps } from "class-variance-authority";
import * as React from "react";

import { cn } from "@/lib/utils";

const badgeVariants = cva(
  "inline-flex items-center gap-1 rounded-md border px-2 py-0.5 text-[11px] font-medium tracking-wide",
  {
    variants: {
      tone: {
        neutral: "border-line bg-panel2 text-muted",
        good: "border-emerald-500/30 bg-emerald-500/10 text-emerald-300",
        warn: "border-amber-500/30 bg-amber-500/10 text-amber-300",
        bad: "border-rose-500/30 bg-rose-500/10 text-rose-300",
        info: "border-sky-500/30 bg-sky-500/10 text-sky-300",
        shadow: "border-violet-500/30 bg-violet-500/10 text-violet-300",
      },
    },
    defaultVariants: { tone: "neutral" },
  },
);

export function Badge({
  className,
  tone,
  ...props
}: React.HTMLAttributes<HTMLSpanElement> & VariantProps<typeof badgeVariants>) {
  return <span className={cn(badgeVariants({ tone }), className)} {...props} />;
}

/** Maps operational risk/pressure levels onto the badge palette. */
export function toneForLevel(level: string): "good" | "warn" | "bad" | "info" {
  switch (level) {
    case "LOW":
    case "NORMAL":
      return "good";
    case "MODERATE":
    case "ELEVATED":
      return "info";
    case "HIGH":
      return "warn";
    case "CRITICAL":
      return "bad";
    default:
      return "info";
  }
}
