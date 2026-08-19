"use client";

import {
  Activity,
  BedDouble,
  ClipboardCheck,
  LayoutDashboard,
  LogOut,
  Network,
  ScrollText,
  TrendingUp,
  Waves,
} from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import * as React from "react";

import { useSession } from "@/components/session-provider";
import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";

const NAV = [
  { href: "/", label: "Overview", icon: LayoutDashboard },
  { href: "/capacity", label: "Capacity & Beds", icon: BedDouble },
  { href: "/forecast", label: "Forecast", icon: TrendingUp },
  { href: "/recommendations", label: "Recommendations", icon: ClipboardCheck },
  { href: "/simulator", label: "Surge Simulator", icon: Waves },
  { href: "/district", label: "District Network", icon: Network },
  { href: "/audit", label: "Audit Trail", icon: ScrollText },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const { user, ready, hospitals, hospitalId, setHospitalId, logout } = useSession();

  React.useEffect(() => {
    if (ready && !user && pathname !== "/login") router.replace("/login");
  }, [ready, user, pathname, router]);

  if (pathname === "/login") return <>{children}</>;

  if (!ready || !user) {
    return (
      <div className="flex min-h-screen items-center justify-center text-sm text-muted">
        Loading operations console…
      </div>
    );
  }

  return (
    <div className="flex min-h-screen">
      <aside className="hidden w-60 shrink-0 flex-col border-r border-line bg-panel/60 lg:flex">
        <div className="flex items-center gap-2 px-5 py-5">
          <Activity className="h-5 w-5 text-accent" />
          <div>
            <div className="text-sm font-semibold tracking-wide">SwasthyaGrid</div>
            <div className="text-[10px] uppercase tracking-widest text-muted">
              Capacity Operations
            </div>
          </div>
        </div>

        <nav className="flex-1 space-y-0.5 px-3">
          {NAV.map(({ href, label, icon: Icon }) => {
            const active = href === "/" ? pathname === "/" : pathname.startsWith(href);
            return (
              <Link
                key={href}
                href={href}
                className={cn(
                  "flex items-center gap-3 rounded-lg px-3 py-2 text-sm transition-colors",
                  active
                    ? "bg-accent/10 text-accent"
                    : "text-muted hover:bg-panel2 hover:text-fg",
                )}
              >
                <Icon className="h-4 w-4" />
                {label}
              </Link>
            );
          })}
        </nav>

        <div className="border-t border-line px-4 py-4">
          <div className="text-xs font-medium text-fg">{user.full_name}</div>
          <div className="mt-1 flex items-center gap-2">
            <Badge tone={user.can_approve ? "good" : "neutral"}>{user.role}</Badge>
          </div>
          <button
            onClick={logout}
            className="mt-3 flex items-center gap-2 text-xs text-muted hover:text-fg"
          >
            <LogOut className="h-3.5 w-3.5" />
            Sign out
          </button>
        </div>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex flex-wrap items-center gap-3 border-b border-line bg-panel/40 px-6 py-3">
          <select
            value={hospitalId}
            onChange={(e) => setHospitalId(e.target.value)}
            className="rounded-lg border border-line bg-panel2 px-3 py-1.5 text-sm text-fg outline-none focus:ring-2 focus:ring-accent/50"
          >
            {hospitals.map((h) => (
              <option key={h.hospital_id} value={h.hospital_id}>
                {h.hospital_name}
              </option>
            ))}
          </select>

          <div className="ml-auto flex items-center gap-2">
            {/* Truthfulness rule: never let a judge mistake this for live hospital data. */}
            <Badge tone="warn">SYNTHETIC DEMONSTRATION DATA</Badge>
            <Badge tone="info">DEMO MODE</Badge>
          </div>
        </header>

        <main className="min-w-0 flex-1 px-6 py-6">{children}</main>

        <footer className="border-t border-line px-6 py-3 text-[11px] leading-relaxed text-muted">
          Operational decision support only. SwasthyaGrid does not diagnose, prescribe,
          discharge or transfer patients. Every recommendation requires authorised human
          approval and is recorded in the audit trail.
        </footer>
      </div>
    </div>
  );
}
