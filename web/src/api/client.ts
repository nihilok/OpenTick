import { Capacitor } from "@capacitor/core";
import createClient from "openapi-fetch";
import type { components, paths } from "./schema";

const TOKEN_STORAGE_KEY = "opentick.access_token";

export const API_BASE_URL =
  import.meta.env.VITE_API_URL?.replace(/\/$/, "") ||
  (Capacitor.isNativePlatform() ? "https://opentick.jarv.dev/api/v1" : "/api/v1");

export type AuthMeResponse = components["schemas"]["AuthMeResponse"];
export type HouseholdMemberResponse = components["schemas"]["HouseholdMemberResponse"];
export type ListResponse = components["schemas"]["ListResponse"];
export type TaskResponse = components["schemas"]["TaskResponse"];
export type MatrixResponse = components["schemas"]["MatrixResponse"];
export type HabitResponse = components["schemas"]["HabitResponse"];
export type HabitStatsResponse = components["schemas"]["HabitStatsResponse"];
export type IntegrationResponse = components["schemas"]["IntegrationResponse"];
export type ImportSummaryResponse = components["schemas"]["ImportSummaryResponse"];
export type Visibility = TaskResponse["visibility"];
export type TaskStatus = TaskResponse["status"];
export type HabitLogStatus = components["schemas"]["HabitLogUpsert"]["status"];

export function getStoredToken(): string | null {
  return localStorage.getItem(TOKEN_STORAGE_KEY);
}

export function setStoredToken(token: string | null): void {
  if (token) {
    localStorage.setItem(TOKEN_STORAGE_KEY, token);
  } else {
    localStorage.removeItem(TOKEN_STORAGE_KEY);
  }
}

export const api = createClient<paths>({
  baseUrl: API_BASE_URL,
});

api.use({
  onRequest({ request }) {
    const token = getStoredToken();
    if (token) {
      request.headers.set("Authorization", `Bearer ${token}`);
    }
    return request;
  },
});

export function todayIsoDate(): string {
  const now = new Date();
  const y = now.getFullYear();
  const m = String(now.getMonth() + 1).padStart(2, "0");
  const d = String(now.getDate()).padStart(2, "0");
  return `${y}-${m}-${d}`;
}
