import { Capacitor } from "@capacitor/core";
import createClient from "openapi-fetch";
import type { components, paths } from "./schema";

const TOKEN_STORAGE_KEY = "opentick.access_token";
const SERVER_URL_STORAGE_KEY = "opentick.server_url";

export function normalizeServerUrl(raw: string): string {
  let url = raw.trim().replace(/\/+$/, "");
  if (!url) return "";
  if (!/^https?:\/\//i.test(url)) {
    url = `https://${url}`;
  }
  url = url.replace(/\/api\/v1\/?$/i, "").replace(/\/+$/, "");
  return url;
}

export function getStoredServerUrl(): string | null {
  const raw = localStorage.getItem(SERVER_URL_STORAGE_KEY);
  return raw ? normalizeServerUrl(raw) : null;
}

export function isBundledNative(): boolean {
  return Capacitor.isNativePlatform() && window.location.hostname === "localhost";
}

export function getApiBaseUrl(): string {
  const stored = getStoredServerUrl();
  if (stored) {
    return `${stored}/api/v1`;
  }
  const envUrl = import.meta.env.VITE_API_URL?.replace(/\/$/, "");
  if (envUrl) {
    return envUrl;
  }
  if (isBundledNative()) {
    return "";
  }
  return "/api/v1";
}

function createApiClient() {
  const client = createClient<paths>({
    baseUrl: getApiBaseUrl(),
  });
  client.use({
    onRequest({ request }) {
      const token = getStoredToken();
      if (token) {
        request.headers.set("Authorization", `Bearer ${token}`);
      }
      return request;
    },
  });
  return client;
}

export let api = createApiClient();

export function setStoredServerUrl(raw: string | null): void {
  const normalized = raw ? normalizeServerUrl(raw) : "";
  if (normalized) {
    localStorage.setItem(SERVER_URL_STORAGE_KEY, normalized);
  } else {
    localStorage.removeItem(SERVER_URL_STORAGE_KEY);
  }
  api = createApiClient();
}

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

export function todayIsoDate(): string {
  const now = new Date();
  const y = now.getFullYear();
  const m = String(now.getMonth() + 1).padStart(2, "0");
  const d = String(now.getDate()).padStart(2, "0");
  return `${y}-${m}-${d}`;
}
