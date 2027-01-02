import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Bell, BellOff, RefreshCw, Upload } from "lucide-react";
import { useEffect, useState } from "react";
import {
  api,
  getApiBaseUrl,
  getStoredToken,
  type ImportSummaryResponse,
  type Visibility,
} from "../api/client";
import * as ui from "../components/ui.css";
import {
  isNativeAndroid,
  type NativePermissionStatus,
  ReminderOverlay,
  requestNativeNotificationPermission,
} from "../native/reminders";
import { AISettingsCard } from "./AISettingsCard";
import { HouseholdMembersCard } from "./HouseholdMembersCard";
import * as s from "./SettingsView.css";

function urlBase64ToUint8Array(base64String: string): Uint8Array<ArrayBuffer> {
  const padding = "=".repeat((4 - (base64String.length % 4)) % 4);
  const base64 = (base64String + padding).replace(/-/g, "+").replace(/_/g, "/");
  const raw = window.atob(base64);
  const output = new Uint8Array(new ArrayBuffer(raw.length));
  for (let i = 0; i < raw.length; i++) {
    output[i] = raw.charCodeAt(i);
  }
  return output;
}

interface SettingsViewProps {
  role: string;
}

export function SettingsView({ role }: SettingsViewProps) {
  const qc = useQueryClient();
  const [file, setFile] = useState<File | null>(null);
  const [visibility, setVisibility] = useState<Visibility>("private");
  const [summary, setSummary] = useState<ImportSummaryResponse | null>(null);
  const [importError, setImportError] = useState<string | null>(null);
  const [importing, setImporting] = useState(false);
  const [pushSubscribed, setPushSubscribed] = useState(false);
  const [pushBusy, setPushBusy] = useState(false);
  const [pushMessage, setPushMessage] = useState<string | null>(null);
  const [nativePerms, setNativePerms] = useState<NativePermissionStatus | null>(null);

  const isAndroidApp = isNativeAndroid();

  useEffect(() => {
    if (!isAndroidApp) return;
    const refresh = () => {
      void ReminderOverlay.getPermissionStatus()
        .then(setNativePerms)
        .catch(() => {
          // ignore
        });
    };
    refresh();
    window.addEventListener("focus", refresh);
    document.addEventListener("visibilitychange", refresh);
    return () => {
      window.removeEventListener("focus", refresh);
      document.removeEventListener("visibilitychange", refresh);
    };
  }, [isAndroidApp]);

  const pushSupported =
    typeof window !== "undefined" &&
    "serviceWorker" in navigator &&
    "PushManager" in window &&
    "Notification" in window;

  const pushConfigQuery = useQuery({
    queryKey: ["push-config"],
    queryFn: async () => {
      const { data, error } = await api.GET("/push/config");
      if (error) throw error;
      return data;
    },
  });

  useEffect(() => {
    if (!pushSupported) return;
    void navigator.serviceWorker.ready
      .then((reg) => reg.pushManager.getSubscription())
      .then((sub) => setPushSubscribed(Boolean(sub)))
      .catch(() => {
        // ignore check failure
      });
  }, [pushSupported]);

  async function enablePush() {
    if (!pushSupported || !pushConfigQuery.data?.vapid_public_key) return;
    setPushBusy(true);
    setPushMessage(null);
    try {
      const permission = await Notification.requestPermission();
      if (permission !== "granted") {
        setPushMessage("Notification permission denied in browser settings.");
        return;
      }
      const reg = await navigator.serviceWorker.ready;
      const sub = await reg.pushManager.subscribe({
        userVisibleOnly: true,
        applicationServerKey: urlBase64ToUint8Array(pushConfigQuery.data.vapid_public_key),
      });
      const json = sub.toJSON();
      if (!json.endpoint || !json.keys?.p256dh || !json.keys?.auth) {
        setPushMessage("Could not read push subscription keys.");
        return;
      }
      const { error } = await api.POST("/push/subscriptions", {
        body: {
          endpoint: json.endpoint,
          keys: { p256dh: json.keys.p256dh, auth: json.keys.auth },
          user_agent: navigator.userAgent.slice(0, 200),
        },
      });
      if (error) {
        setPushMessage("Failed to save push subscription on server.");
        return;
      }
      setPushSubscribed(true);
      setPushMessage("Notifications enabled for this device.");
    } catch {
      setPushMessage("Could not enable push notifications.");
    } finally {
      setPushBusy(false);
    }
  }

  async function disablePush() {
    if (!pushSupported) return;
    setPushBusy(true);
    setPushMessage(null);
    try {
      const reg = await navigator.serviceWorker.ready;
      const sub = await reg.pushManager.getSubscription();
      if (sub) {
        await api.DELETE("/push/subscriptions", {
          params: { query: { endpoint: sub.endpoint } },
        });
        await sub.unsubscribe();
      }
      setPushSubscribed(false);
      setPushMessage("Notifications disabled for this device.");
    } catch {
      setPushMessage("Could not disable push notifications.");
    } finally {
      setPushBusy(false);
    }
  }

  const integrationsQuery = useQuery({
    queryKey: ["integrations"],
    queryFn: async () => {
      const { data, error } = await api.GET("/integrations");
      if (error) throw error;
      return data;
    },
  });

  const triggerSync = useMutation({
    mutationFn: async (connectionId: string) => {
      const { data, error } = await api.POST("/integrations/{connection_id}/sync", {
        params: { path: { connection_id: connectionId } },
      });
      if (error) throw error;
      return data;
    },
  });

  const updateConfig = useMutation({
    mutationFn: async ({
      id,
      config_json,
    }: {
      id: string;
      config_json: Record<string, unknown>;
    }) => {
      const { error } = await api.PATCH("/integrations/{connection_id}", {
        params: { path: { connection_id: id } },
        body: { config_json },
      });
      if (error) throw error;
    },
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["integrations"] });
    },
  });

  const [remoteListsByConn, setRemoteListsByConn] = useState<
    Record<string, Array<{ id: string; title: string }>>
  >({});
  const [remoteListError, setRemoteListError] = useState<string | null>(null);

  async function loadRemoteLists(connId: string) {
    setRemoteListError(null);
    try {
      const token = getStoredToken();
      const resp = await fetch(`${getApiBaseUrl()}/integrations/${connId}/remote-lists`, {
        headers: token ? { Authorization: `Bearer ${token}` } : undefined,
      });
      if (!resp.ok) {
        setRemoteListError(`Could not load lists (HTTP ${resp.status}).`);
        return;
      }
      const data = (await resp.json()) as Array<{ id: string; title: string }>;
      setRemoteListsByConn((prev) => ({ ...prev, [connId]: data }));
    } catch {
      setRemoteListError("Could not reach server to load remote lists.");
    }
  }

  function providerLabel(provider: string): string {
    if (provider === "skylight") return "Skylight Calendar";
    if (provider === "google_calendar") return "Google Calendar";
    if (provider === "google_tasks") return "Google Tasks";
    if (provider === "microsoft_todo") return "Microsoft To Do";
    return provider;
  }

  const toggleEnabled = useMutation({
    mutationFn: async ({ id, enabled }: { id: string; enabled: boolean }) => {
      const { error } = await api.PATCH("/integrations/{connection_id}", {
        params: { path: { connection_id: id } },
        body: { enabled },
      });
      if (error) throw error;
    },
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["integrations"] });
    },
  });

  async function runImport(dryRun: boolean) {
    if (!file) return;
    setImportError(null);
    setImporting(true);
    try {
      const form = new FormData();
      form.append("file", file);
      const token = getStoredToken();
      const resp = await fetch(
        `${getApiBaseUrl()}/imports/ticktick-csv?dry_run=${dryRun}&visibility=${visibility}`,
        {
          method: "POST",
          headers: token ? { Authorization: `Bearer ${token}` } : undefined,
          body: form,
        },
      );
      if (!resp.ok) {
        setImportError(`Import failed (HTTP ${resp.status}).`);
        return;
      }
      const data = (await resp.json()) as ImportSummaryResponse;
      setSummary(data);
      if (!dryRun) {
        void qc.invalidateQueries({ queryKey: ["tasks"] });
        void qc.invalidateQueries({ queryKey: ["lists"] });
        void qc.invalidateQueries({ queryKey: ["matrix"] });
      }
    } catch {
      setImportError("Could not upload CSV.");
    } finally {
      setImporting(false);
    }
  }

  const integrations = integrationsQuery.data ?? [];

  return (
    <div className={s.stack}>
      <header className={ui.pageHeader}>
        <div>
          <h1 className={ui.title}>Sync & Import</h1>
          <p className={ui.subtitle}>
            Manage external connections and import TickTick v7 CSV backups.
          </p>
        </div>
      </header>

      {isAndroidApp ? (
        <section className={ui.card}>
          <h2 className={s.sectionTitle}>Android Bottom-Sheet Reminders</h2>
          <p className={s.sectionSub}>
            Exact offline alarms with TickTick-style pop-ups over other apps and the lock screen.
          </p>

          <div className={s.actions}>
            <span className={ui.badgeMuted}>
              Notifications: {nativePerms?.notifications ? "on" : "off"}
            </span>
            <span className={ui.badgeMuted}>
              Exact alarms: {nativePerms?.exactAlarm ? "on" : "off"}
            </span>
            <span className={ui.badgeMuted}>
              Overlay pop-up: {nativePerms?.overlay ? "on" : "off"}
            </span>
            <span className={ui.badgeMuted}>
              Lock-screen intent: {nativePerms?.fullScreenIntent ? "on" : "off"}
            </span>
          </div>

          <div className={s.actions} style={{ marginTop: 12 }}>
            {!nativePerms?.notifications && (
              <button
                type="button"
                className={ui.ghostBtn}
                onClick={() => {
                  void requestNativeNotificationPermission().then(() =>
                    ReminderOverlay.getPermissionStatus().then(setNativePerms),
                  );
                }}
              >
                Allow notifications
              </button>
            )}
            {!nativePerms?.exactAlarm && (
              <button
                type="button"
                className={ui.ghostBtn}
                onClick={() => void ReminderOverlay.requestExactAlarmPermission()}
              >
                Allow exact alarms
              </button>
            )}
            {!nativePerms?.overlay && (
              <button
                type="button"
                className={ui.ghostBtn}
                onClick={() => void ReminderOverlay.requestOverlayPermission()}
              >
                Allow overlay pop-up
              </button>
            )}
            {!nativePerms?.fullScreenIntent && (
              <button
                type="button"
                className={ui.ghostBtn}
                onClick={() => void ReminderOverlay.requestFullScreenIntentPermission()}
              >
                Allow lock-screen pop-up
              </button>
            )}
            <button
              type="button"
              className={ui.primaryBtn}
              onClick={() =>
                void ReminderOverlay.showPreview({
                  title: "Empty the dishwasher",
                  notes: "TickTick-style floating bottom-sheet reminder preview.",
                  quadrant: "Q1",
                })
              }
            >
              Test bottom sheet
            </button>
          </div>
        </section>
      ) : (
        <section className={ui.card}>
          <h2 className={s.sectionTitle}>Notifications (Web Push)</h2>
          <p className={s.sectionSub}>
            Get notified on this device when a task with a due time is reached.
          </p>

          {!pushSupported ? (
            <div className={ui.emptyState}>
              Push notifications are not supported in this browser.
            </div>
          ) : !pushConfigQuery.data?.enabled ? (
            <div className={ui.emptyState}>Server VAPID keys are not configured yet.</div>
          ) : (
            <div className={s.actions}>
              {pushSubscribed ? (
                <button
                  type="button"
                  className={ui.ghostBtn}
                  disabled={pushBusy}
                  onClick={() => void disablePush()}
                >
                  <BellOff size={14} />
                  Disable notifications
                </button>
              ) : (
                <button
                  type="button"
                  className={ui.primaryBtn}
                  disabled={pushBusy}
                  onClick={() => void enablePush()}
                >
                  <Bell size={14} />
                  Enable notifications
                </button>
              )}
            </div>
          )}

          {pushMessage && <div className={s.summaryBox}>{pushMessage}</div>}
        </section>
      )}

      <section className={ui.card}>
        <h2 className={s.sectionTitle}>Integrations</h2>
        <p className={s.sectionSub}>
          Only household-visible tasks enqueue to Skylight and Google Calendar.
        </p>

        {integrations.length === 0 ? (
          <div className={ui.emptyState}>No integrations configured.</div>
        ) : (
          integrations.map((conn) => {
            const cfg = (conn.config_json ?? {}) as Record<string, unknown>;
            const provider = conn.provider as string;
            const isTaskSync = provider === "google_tasks" || provider === "microsoft_todo";
            const defaultVis = cfg.default_visibility === "household" ? "household" : "private";
            const remoteListId =
              typeof cfg.remote_list_id === "string" ? cfg.remote_list_id : "@default";
            const lastPullAt = typeof cfg.last_pull_at === "string" ? cfg.last_pull_at : null;
            const remoteLists = remoteListsByConn[conn.id] ?? [];

            return (
              <div key={conn.id} className={s.row}>
                <div className={s.info}>
                  <span className={s.providerName}>{providerLabel(provider)}</span>
                  <div className={s.actions}>
                    <span className={ui.badgeMuted}>state: {conn.auth_state}</span>
                    <span className={ui.badgeMuted}>{conn.enabled ? "enabled" : "disabled"}</span>
                    {isTaskSync && lastPullAt && (
                      <span className={ui.badgeMuted}>
                        pulled: {new Date(lastPullAt).toLocaleTimeString()}
                      </span>
                    )}
                  </div>
                  {isTaskSync && role === "owner" && (
                    <div className={s.actions} style={{ marginTop: 8 }}>
                      <select
                        className={ui.input}
                        aria-label="Inbound task visibility"
                        value={defaultVis}
                        onChange={(e) =>
                          updateConfig.mutate({
                            id: conn.id,
                            config_json: {
                              ...cfg,
                              default_visibility: e.target.value,
                            },
                          })
                        }
                      >
                        <option value="private">Inbound: Private (Mine)</option>
                        <option value="household">Inbound: Household</option>
                      </select>
                      {provider === "google_tasks" &&
                        (remoteLists.length > 0 ? (
                          <select
                            className={ui.input}
                            aria-label="Google Tasks list"
                            value={remoteListId}
                            onChange={(e) =>
                              updateConfig.mutate({
                                id: conn.id,
                                config_json: {
                                  ...cfg,
                                  remote_list_id: e.target.value,
                                },
                              })
                            }
                          >
                            {remoteLists.map((lst) => (
                              <option key={lst.id} value={lst.id}>
                                {lst.title}
                              </option>
                            ))}
                          </select>
                        ) : (
                          <button
                            type="button"
                            className={ui.ghostBtn}
                            onClick={() => void loadRemoteLists(conn.id)}
                          >
                            Pick list
                          </button>
                        ))}
                    </div>
                  )}
                </div>
                <div className={s.actions}>
                  {role === "owner" && (
                    <button
                      type="button"
                      className={ui.ghostBtn}
                      onClick={() => toggleEnabled.mutate({ id: conn.id, enabled: !conn.enabled })}
                    >
                      {conn.enabled ? "Disable" : "Enable"}
                    </button>
                  )}
                  <button
                    type="button"
                    className={ui.primaryBtn}
                    onClick={() => triggerSync.mutate(conn.id)}
                    disabled={!conn.enabled || triggerSync.isPending}
                  >
                    <RefreshCw size={13} />
                    Sync
                  </button>
                </div>
              </div>
            );
          })
        )}
        {remoteListError && <div className={s.summaryBox}>{remoteListError}</div>}
      </section>

      <section className={ui.card}>
        <h2 className={s.sectionTitle}>Import TickTick CSV</h2>
        <p className={s.sectionSub}>
          Preview with dry run first. Imported tasks never push to Skylight or Google Calendar.
        </p>

        <div className={s.actions}>
          <input
            type="file"
            accept=".csv,text/csv"
            onChange={(e) => setFile(e.target.files?.[0] ?? null)}
          />
          <select
            className={ui.input}
            value={visibility}
            onChange={(e) => setVisibility(e.target.value as Visibility)}
            aria-label="Import visibility"
          >
            <option value="private">Private (recommended for work/personal)</option>
            <option value="household">Household (shared with spouse)</option>
          </select>
          <button
            type="button"
            className={ui.ghostBtn}
            disabled={!file || importing}
            onClick={() => void runImport(true)}
          >
            Preview (dry run)
          </button>
          <button
            type="button"
            className={ui.primaryBtn}
            disabled={!file || importing}
            onClick={() => void runImport(false)}
          >
            <Upload size={14} />
            Import
          </button>
        </div>

        {importError && <div className={s.summaryBox}>{importError}</div>}

        {summary && (
          <div className={s.summaryBox}>
            <strong>{summary.dry_run ? "Dry-run preview" : "Import complete"}</strong> —{" "}
            {summary.total_rows} rows · {summary.created_tasks}{" "}
            {summary.dry_run ? "would be created" : "created"} · {summary.skipped_tasks} skipped ·{" "}
            {summary.created_lists} lists · {summary.created_tags} tags
          </div>
        )}
      </section>

      <AISettingsCard role={role} />
      <HouseholdMembersCard role={role} />
    </div>
  );
}
