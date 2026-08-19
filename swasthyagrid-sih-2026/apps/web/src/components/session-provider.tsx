"use client";

import { useRouter } from "next/navigation";
import * as React from "react";

import { api, clearSession, getStoredUser, getToken, storeSession } from "@/lib/api";
import type { CapacitySummary, User } from "@/lib/types";

type SessionState = {
  user: User | null;
  ready: boolean;
  hospitals: CapacitySummary[];
  hospitalId: string;
  hospital: CapacitySummary | null;
  district: string;
  setHospitalId: (id: string) => void;
  login: (username: string, password: string) => Promise<void>;
  logout: () => void;
  refreshHospitals: () => Promise<void>;
};

const Ctx = React.createContext<SessionState | null>(null);

export function SessionProvider({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const [user, setUser] = React.useState<User | null>(null);
  const [ready, setReady] = React.useState(false);
  const [hospitals, setHospitals] = React.useState<CapacitySummary[]>([]);
  const [hospitalId, setHospitalId] = React.useState("");

  const refreshHospitals = React.useCallback(async () => {
    const list = await api.hospitals();
    setHospitals(list);
    setHospitalId((current) => current || list.find((h) => h.is_primary)?.hospital_id || "");
  }, []);

  // Restore a stored session on first paint so a reload does not drop the operator
  // back to the login screen mid-demo. Every state update happens after an await,
  // so nothing is set synchronously inside the effect body.
  React.useEffect(() => {
    let cancelled = false;

    void (async () => {
      const stored = getStoredUser();
      if (!stored || !getToken()) {
        await Promise.resolve();
        if (!cancelled) setReady(true);
        return;
      }
      try {
        const list = await api.hospitals();
        if (cancelled) return;
        setUser(stored);
        setHospitals(list);
        setHospitalId(
          (current) => current || list.find((h) => h.is_primary)?.hospital_id || "",
        );
      } catch {
        clearSession();
      } finally {
        if (!cancelled) setReady(true);
      }
    })();

    return () => {
      cancelled = true;
    };
  }, []);

  const login = React.useCallback(
    async (username: string, password: string) => {
      const res = await api.login(username, password);
      storeSession(res.access_token, res.user);
      setUser(res.user);
      await refreshHospitals();
      router.push("/");
    },
    [refreshHospitals, router],
  );

  const logout = React.useCallback(() => {
    clearSession();
    setUser(null);
    setHospitals([]);
    setHospitalId("");
    router.push("/login");
  }, [router]);

  const hospital = hospitals.find((h) => h.hospital_id === hospitalId) ?? null;

  const value: SessionState = {
    user,
    ready,
    hospitals,
    hospitalId,
    hospital,
    district: hospital?.district ?? "Ranipet",
    setHospitalId,
    login,
    logout,
    refreshHospitals,
  };

  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useSession() {
  const ctx = React.useContext(Ctx);
  if (!ctx) throw new Error("useSession must be used inside SessionProvider");
  return ctx;
}
