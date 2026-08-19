"use client";

import type {
  AuditEvent,
  Bed,
  CapacityDetail,
  CapacitySummary,
  DecisionResult,
  DistrictOverview,
  Forecast,
  OptimisationResult,
  Recommendation,
  Resource,
  SimulationResult,
  User,
} from "./types";

export const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE ?? "http://localhost:8000/api/v1";

const TOKEN_KEY = "swasthyagrid.token";
const USER_KEY = "swasthyagrid.user";

export function getToken(): string | null {
  if (typeof window === "undefined") return null;
  return window.localStorage.getItem(TOKEN_KEY);
}

export function getStoredUser(): User | null {
  if (typeof window === "undefined") return null;
  const raw = window.localStorage.getItem(USER_KEY);
  return raw ? (JSON.parse(raw) as User) : null;
}

export function storeSession(token: string, user: User) {
  window.localStorage.setItem(TOKEN_KEY, token);
  window.localStorage.setItem(USER_KEY, JSON.stringify(user));
}

export function clearSession() {
  window.localStorage.removeItem(TOKEN_KEY);
  window.localStorage.removeItem(USER_KEY);
}

/** Thrown for any non-2xx response, carrying the API's error detail. */
export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = getToken();
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...(init.headers ?? {}),
    },
    cache: "no-store",
  });

  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      detail = body.detail ?? body.error ?? detail;
    } catch {
      /* non-JSON error body; keep the status message */
    }
    if (res.status === 401) clearSession();
    throw new ApiError(res.status, detail);
  }
  return (await res.json()) as T;
}

export const api = {
  login: (username: string, password: string) =>
    request<{ access_token: string; user: User }>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ username, password }),
    }),

  health: () => request<{ status: string; demo_mode: boolean }>("/health"),

  hospitals: () => request<CapacitySummary[]>("/hospitals"),

  summary: (hospitalId: string) =>
    request<CapacitySummary>(`/dashboard/summary?hospital_id=${hospitalId}`),

  capacity: (hospitalId: string) =>
    request<CapacityDetail>(`/dashboard/capacity?hospital_id=${hospitalId}`),

  wardBeds: (wardId: string) => request<Bed[]>(`/wards/${wardId}/beds`),

  resources: (hospitalId: string) =>
    request<Resource[]>(`/hospitals/${hospitalId}/resources`),

  forecast: (hospitalId: string, surge = 1.0) =>
    request<Forecast>(
      `/forecast?hospital_id=${hospitalId}&surge_multiplier=${surge}`,
    ),

  runOptimisation: (hospitalId: string, scenario = "BASELINE", surge = 1.0) =>
    request<OptimisationResult>("/optimisation/run", {
      method: "POST",
      body: JSON.stringify({
        hospital_id: hospitalId,
        scenario,
        surge_multiplier: surge,
      }),
    }),

  recommendations: (hospitalId: string, status?: string) =>
    request<Recommendation[]>(
      `/recommendations?hospital_id=${hospitalId}${status ? `&status=${status}` : ""}`,
    ),

  approve: (id: string, note: string) =>
    request<DecisionResult>(`/recommendations/${id}/approve`, {
      method: "POST",
      body: JSON.stringify({ note }),
    }),

  reject: (id: string, note: string) =>
    request<DecisionResult>(`/recommendations/${id}/reject`, {
      method: "POST",
      body: JSON.stringify({ note }),
    }),

  simulate: (
    hospitalId: string,
    surgePct: number,
    eventType: string,
    horizonHours = 24,
  ) =>
    request<SimulationResult>("/simulator/run", {
      method: "POST",
      body: JSON.stringify({
        hospital_id: hospitalId,
        surge_pct: surgePct,
        event_type: eventType,
        horizon_hours: horizonHours,
      }),
    }),

  district: (district: string, surge?: number) =>
    request<DistrictOverview>(
      `/districts/${encodeURIComponent(district)}/overview${
        surge ? `?surge_multiplier=${surge}` : ""
      }`,
    ),

  audit: (hospitalId?: string, limit = 100) =>
    request<AuditEvent[]>(
      `/audit?limit=${limit}${hospitalId ? `&hospital_id=${hospitalId}` : ""}`,
    ),

  resetDemo: () => request<Record<string, unknown>>("/demo/reset", { method: "POST" }),
};
