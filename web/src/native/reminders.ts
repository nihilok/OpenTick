import { Capacitor, registerPlugin } from "@capacitor/core";
import { LocalNotifications } from "@capacitor/local-notifications";
import type { HabitResponse, TaskResponse } from "../api/client";

export interface NativePermissionStatus {
  exactAlarm: boolean;
  overlay: boolean;
  notifications: boolean;
  fullScreenIntent: boolean;
}

export interface NativeAlarmItem {
  taskId: string;
  title: string;
  notes: string;
  quadrant: string;
  dueAtMs: number;
}

interface ReminderOverlayPlugin {
  configureApi(opts: { apiBaseUrl: string; accessToken: string }): Promise<void>;
  clearAuth(): Promise<void>;
  getPermissionStatus(): Promise<NativePermissionStatus>;
  requestOverlayPermission(): Promise<void>;
  requestExactAlarmPermission(): Promise<void>;
  requestFullScreenIntentPermission(): Promise<void>;
  syncAlarms(opts: { alarms: NativeAlarmItem[] }): Promise<void>;
  showPreview(opts?: {
    taskId?: string;
    title?: string;
    notes?: string;
    quadrant?: string;
  }): Promise<void>;
  saveFile(opts: {
    filename: string;
    mimeType: string;
    base64: string;
  }): Promise<{ uri: string; filename: string }>;
  recognizeSpeech(opts?: { lang?: string }): Promise<{ text: string }>;
}

export const ReminderOverlay = registerPlugin<ReminderOverlayPlugin>("ReminderOverlay");

export function isNativeAndroid(): boolean {
  return Capacitor.isNativePlatform() && Capacitor.getPlatform() === "android";
}

function parseTaskDueMs(dueDate: string, dueTime: string): number | null {
  const dateParts = dueDate.split("-").map(Number);
  const timeParts = dueTime.split(":").map(Number);
  if (dateParts.length !== 3 || timeParts.length < 2) return null;
  const [y, m, d] = dateParts;
  const [hh, mm] = timeParts;
  if ([y, m, d, hh, mm].some((n) => Number.isNaN(n))) return null;
  return new Date(y, m - 1, d, hh, mm, 0, 0).getTime();
}

export async function configureNativeReminderAuth(
  apiBaseUrl: string,
  accessToken: string,
): Promise<void> {
  if (!isNativeAndroid()) return;
  try {
    await ReminderOverlay.configureApi({ apiBaseUrl, accessToken });
  } catch {
    // ignore plugin failures outside Android shell
  }
}

export async function clearNativeReminderAuth(): Promise<void> {
  if (!isNativeAndroid()) return;
  try {
    await ReminderOverlay.clearAuth();
    await ReminderOverlay.syncAlarms({ alarms: [] });
  } catch {
    // ignore
  }
}

function nextDailyTriggerMs(hhmm: string, nowMs: number): number | null {
  const parts = hhmm.split(":").map(Number);
  if (parts.length < 2) return null;
  const [hh, mm] = parts;
  if (Number.isNaN(hh) || Number.isNaN(mm)) return null;
  const now = new Date(nowMs);
  const candidate = new Date(now.getFullYear(), now.getMonth(), now.getDate(), hh, mm, 0, 0);
  if (candidate.getTime() <= nowMs + 5000) {
    candidate.setDate(candidate.getDate() + 1);
  }
  return candidate.getTime();
}

export async function syncNativeReminders(
  tasks: TaskResponse[],
  habits: HabitResponse[] = [],
): Promise<number> {
  if (!isNativeAndroid()) return 0;
  const now = Date.now();
  const alarms: NativeAlarmItem[] = [];

  for (const task of tasks) {
    if (task.status !== "open" || !task.due_date || !task.due_time) continue;
    const dueAtMs = parseTaskDueMs(task.due_date, task.due_time);
    if (!dueAtMs || dueAtMs <= now + 5000) continue;
    alarms.push({
      taskId: task.id,
      title: task.title,
      notes: task.notes ?? "",
      quadrant: task.eisenhower_quadrant,
      dueAtMs,
    });
  }

  for (const habit of habits) {
    const cfg = habit.frequency_config;
    if (!cfg || typeof cfg !== "object") continue;
    const times = (cfg as Record<string, unknown>).reminder_times;
    if (!Array.isArray(times)) continue;
    for (const rawTime of times) {
      if (typeof rawTime !== "string") continue;
      const dueAtMs = nextDailyTriggerMs(rawTime, now);
      if (!dueAtMs) continue;
      alarms.push({
        taskId: `habit:${habit.id}:${rawTime}`,
        title: habit.name,
        notes: "Habit reminder",
        quadrant: "HABIT",
        dueAtMs,
      });
    }
  }

  await ReminderOverlay.syncAlarms({ alarms });
  return alarms.length;
}

export async function saveNativeFile(
  filename: string,
  mimeType: string,
  blob: Blob,
): Promise<boolean> {
  if (!isNativeAndroid()) return false;
  const buf = await blob.arrayBuffer();
  const bytes = new Uint8Array(buf);
  let binary = "";
  const chunkSize = 0x8000;
  for (let i = 0; i < bytes.length; i += chunkSize) {
    binary += String.fromCharCode(...bytes.subarray(i, i + chunkSize));
  }
  const base64 = btoa(binary);
  await ReminderOverlay.saveFile({ filename, mimeType, base64 });
  return true;
}

export async function requestNativeNotificationPermission(): Promise<boolean> {
  if (!isNativeAndroid()) return false;
  try {
    const result = await LocalNotifications.requestPermissions();
    return result.display === "granted";
  } catch {
    return false;
  }
}

export async function recognizeNativeSpeech(lang?: string): Promise<string> {
  const result = await ReminderOverlay.recognizeSpeech({ lang: lang || "en-GB" });
  return result.text ?? "";
}
