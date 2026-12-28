import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { RefreshCw, Upload } from "lucide-react";
import { useState } from "react";
import {
  API_BASE_URL,
  api,
  getStoredToken,
  type ImportSummaryResponse,
  type Visibility,
} from "../api/client";
import * as ui from "../components/ui.css";
import * as s from "./SettingsView.css";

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
        `${API_BASE_URL}/imports/ticktick-csv?dry_run=${dryRun}&visibility=${visibility}`,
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

      <section className={ui.card}>
        <h2 className={s.sectionTitle}>Integrations</h2>
        <p className={s.sectionSub}>
          Only household-visible tasks enqueue to Skylight and Google Calendar.
        </p>

        {integrations.length === 0 ? (
          <div className={ui.emptyState}>No integrations configured.</div>
        ) : (
          integrations.map((conn) => (
            <div key={conn.id} className={s.row}>
              <div className={s.info}>
                <span className={s.providerName}>
                  {conn.provider === "skylight" ? "Skylight Calendar" : "Google Calendar"}
                </span>
                <div className={s.actions}>
                  <span className={ui.badgeMuted}>state: {conn.auth_state}</span>
                  <span className={ui.badgeMuted}>
                    {conn.enabled ? "enabled" : "disabled"}
                  </span>
                </div>
              </div>
              <div className={s.actions}>
                {role === "owner" && (
                  <button
                    type="button"
                    className={ui.ghostBtn}
                    onClick={() =>
                      toggleEnabled.mutate({ id: conn.id, enabled: !conn.enabled })
                    }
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
          ))
        )}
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
            {summary.dry_run ? "would be created" : "created"} · {summary.skipped_tasks}{" "}
            skipped · {summary.created_lists} lists · {summary.created_tags} tags
          </div>
        )}
      </section>
    </div>
  );
}
