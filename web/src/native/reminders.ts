import { Capacitor, registerPlugin } from "@capacitor/core";
import { LocalNotifications } from "@capacitor/local-notifications";
import type { TaskResponse } from "../api/client";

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

export async function syncNativeReminders(tasks: TaskResponse[]): Promise<number> {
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

  await ReminderOverlay.syncAlarms({ alarms });
  return alarms.length;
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
