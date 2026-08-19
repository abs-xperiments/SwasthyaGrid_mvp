"use client";

import { Activity } from "lucide-react";
import * as React from "react";

import { useSession } from "@/components/session-provider";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";

// Demo operators, shown on screen because DEMO_MODE ships with synthetic data only.
const DEMO_ACCOUNTS = [
  { username: "msuper", label: "Medical Superintendent" },
  { username: "bedmanager", label: "Bed Manager" },
  { username: "districtops", label: "District Health Officer" },
  { username: "viewer", label: "Observer (read only)" },
];
const DEMO_PASSWORD = "swasthya2026";

export default function LoginPage() {
  const { login } = useSession();
  const [username, setUsername] = React.useState("msuper");
  const [password, setPassword] = React.useState(DEMO_PASSWORD);
  const [error, setError] = React.useState<string | null>(null);
  const [busy, setBusy] = React.useState(false);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await login(username, password);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Sign-in failed.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center px-6">
      <div className="w-full max-w-md">
        <div className="mb-6 flex items-center gap-3">
          <Activity className="h-7 w-7 text-accent" />
          <div>
            <h1 className="text-xl font-semibold">SwasthyaGrid</h1>
            <p className="text-xs uppercase tracking-widest text-muted">
              Hospital Capacity Operations Console
            </p>
          </div>
        </div>

        <Card>
          <CardContent className="pt-5">
            <form onSubmit={submit} className="space-y-4">
              <div>
                <label className="mb-1 block text-xs text-muted">Operator</label>
                <select
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                  className="w-full rounded-lg border border-line bg-panel2 px-3 py-2 text-sm outline-none focus:ring-2 focus:ring-accent/50"
                >
                  {DEMO_ACCOUNTS.map((a) => (
                    <option key={a.username} value={a.username}>
                      {a.label} — {a.username}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="mb-1 block text-xs text-muted">Password</label>
                <input
                  type="password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="w-full rounded-lg border border-line bg-panel2 px-3 py-2 text-sm outline-none focus:ring-2 focus:ring-accent/50"
                />
              </div>

              {error && (
                <p className="rounded-lg border border-rose-500/30 bg-rose-500/10 px-3 py-2 text-xs text-rose-300">
                  {error}
                </p>
              )}

              <Button type="submit" disabled={busy} className="w-full">
                {busy ? "Signing in…" : "Sign in"}
              </Button>
            </form>

            <p className="mt-4 border-t border-line pt-4 text-[11px] leading-relaxed text-muted">
              Demonstration environment with synthetic data. Roles differ: the
              Superintendent and Bed Manager can approve operational actions; the Observer
              can only view. No real patient data is present in this system.
            </p>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
