import { AlertTriangle, Inbox } from "lucide-react";

import { Card, CardContent } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";

export function LoadingPanel({ rows = 3 }: { rows?: number }) {
  return (
    <div className="space-y-3">
      {Array.from({ length: rows }).map((_, i) => (
        <Skeleton key={i} className="h-24 w-full" />
      ))}
    </div>
  );
}

export function ErrorPanel({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <Card className="border-rose-500/40">
      <CardContent className="flex items-start gap-3 pt-5">
        <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-rose-400" />
        <div className="text-sm">
          <div className="font-medium text-rose-300">Could not load this view</div>
          <p className="mt-1 text-xs text-muted">{message}</p>
          {onRetry && (
            <button onClick={onRetry} className="mt-2 text-xs text-accent hover:underline">
              Try again
            </button>
          )}
        </div>
      </CardContent>
    </Card>
  );
}

export function EmptyPanel({ title, hint }: { title: string; hint?: string }) {
  return (
    <Card>
      <CardContent className="flex flex-col items-center justify-center gap-2 py-10 text-center">
        <Inbox className="h-6 w-6 text-muted" />
        <div className="text-sm font-medium text-fg">{title}</div>
        {hint && <p className="max-w-md text-xs text-muted">{hint}</p>}
      </CardContent>
    </Card>
  );
}

export function PageHeader({
  title,
  subtitle,
  actions,
}: {
  title: string;
  subtitle?: string;
  actions?: React.ReactNode;
}) {
  return (
    <div className="mb-5 flex flex-wrap items-end justify-between gap-3">
      <div>
        <h1 className="text-lg font-semibold tracking-tight">{title}</h1>
        {subtitle && <p className="mt-1 max-w-3xl text-xs text-muted">{subtitle}</p>}
      </div>
      {actions}
    </div>
  );
}
