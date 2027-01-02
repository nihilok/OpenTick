import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowLeft,
  ChevronLeft,
  ChevronRight,
  Clock,
  Download,
  Lock,
  Plus,
  Trash2,
  Upload,
  Users,
} from "lucide-react";
import { type ChangeEvent, type FormEvent, useEffect, useMemo, useRef, useState } from "react";
import { api, getApiBaseUrl, getStoredToken, todayIsoDate, type Visibility } from "../api/client";
import type { components } from "../api/schema";
import { ConfirmDialog } from "../components/ConfirmDialog";
import * as ui from "../components/ui.css";
import { isNativeAndroid, saveNativeFile } from "../native/reminders";
import * as s from "./TimeTrackersView.css";

type TimeTracker = components["schemas"]["TimeTrackerResponse"];

const COLOURS = ["#2d5a4c", "#2b5c8a", "#b44332", "#9a6b16", "#6b4c9a", "#5f635d"];
const QUICK_DELTAS = [-1, -0.5, 0.5, 1, 2];

function shiftIso(iso: string, deltaDays: number): string {
  const [y, m, d] = iso.split("-").map(Number);
  const dt = new Date(Date.UTC(y, m - 1, d + deltaDays));
  return dt.toISOString().slice(0, 10);
}

function formatDayShort(iso: string): string {
  const [y, m, d] = iso.split("-").map(Number);
  return new Date(Date.UTC(y, m - 1, d)).toLocaleDateString(undefined, {
    weekday: "short",
    timeZone: "UTC",
  });
}

function formatDayFull(iso: string): string {
  const [y, m, d] = iso.split("-").map(Number);
  return new Date(Date.UTC(y, m - 1, d)).toLocaleDateString(undefined, {
    weekday: "short",
    day: "numeric",
    month: "short",
    year: "numeric",
    timeZone: "UTC",
  });
}

function lastFullMonthRange(): { start: string; end: string; label: string } {
  const now = new Date();
  const firstThis = new Date(Date.UTC(now.getFullYear(), now.getMonth(), 1));
  const lastPrev = new Date(firstThis.getTime() - 86_400_000);
  const firstPrev = new Date(Date.UTC(lastPrev.getUTCFullYear(), lastPrev.getUTCMonth(), 1));
  return {
    start: firstPrev.toISOString().slice(0, 10),
    end: lastPrev.toISOString().slice(0, 10),
    label: firstPrev.toLocaleDateString(undefined, {
      month: "long",
      year: "numeric",
      timeZone: "UTC",
    }),
  };
}

async function downloadAuthedFile(path: string, fallbackName: string): Promise<string> {
  const token = getStoredToken();
  const resp = await fetch(`${getApiBaseUrl()}${path}`, {
    headers: token ? { Authorization: `Bearer ${token}` } : undefined,
  });
  if (!resp.ok) throw new Error(`Export failed (HTTP ${resp.status})`);
  const disp = resp.headers.get("content-disposition") ?? "";
  const match = disp.match(/filename="([^"]+)"/);
  const filename = match?.[1] ?? fallbackName;
  const blob = await resp.blob();
  if (isNativeAndroid()) {
    await saveNativeFile(filename, blob.type || "application/octet-stream", blob);
    return filename;
  }
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
  return filename;
}

export function TimeTrackersView() {
  const qc = useQueryClient();
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [newName, setNewName] = useState("");
  const [newUnit, setNewUnit] = useState("h");
  const [newColour, setNewColour] = useState(COLOURS[0]);
  const [newVisibility, setNewVisibility] = useState<Visibility>("private");

  const trackersQuery = useQuery({
    queryKey: ["time-trackers"],
    queryFn: async () => {
      const { data, error } = await api.GET("/time-trackers");
      if (error) throw error;
      return data;
    },
  });

  const createTracker = useMutation({
    mutationFn: async () => {
      const { data, error } = await api.POST("/time-trackers", {
        body: {
          name: newName.trim(),
          unit: newUnit.trim() || "h",
          colour: newColour,
          visibility: newVisibility,
        },
      });
      if (error) throw error;
      return data;
    },
    onSuccess: (created) => {
      setNewName("");
      void qc.invalidateQueries({ queryKey: ["time-trackers"] });
      if (created?.id) setSelectedId(created.id);
    },
  });

  const trackers = trackersQuery.data ?? [];
  const selected = trackers.find((t) => t.id === selectedId) ?? null;

  if (selected) {
    return (
      <TrackerDetail
        tracker={selected}
        onBack={() => setSelectedId(null)}
        onDeleted={() => {
          setSelectedId(null);
          void qc.invalidateQueries({ queryKey: ["time-trackers"] });
        }}
      />
    );
  }

  function handleCreate(e: FormEvent) {
    e.preventDefault();
    if (!newName.trim() || createTracker.isPending) return;
    createTracker.mutate();
  }

  return (
    <div>
      <header className={s.header}>
        <div>
          <h1 className={ui.title}>Time Trackers</h1>
          <p className={ui.subtitle}>
            Track overtime, projects, or side hours with Excel export &amp; JSON backup.
          </p>
        </div>
      </header>

      <form className={s.createForm} onSubmit={handleCreate}>
        <input
          className={ui.input}
          style={{ flex: "1 1 180px", minWidth: "160px" }}
          placeholder="New tracker (e.g. Overtime, Freelance)…"
          value={newName}
          onChange={(e) => setNewName(e.target.value)}
        />
        <input
          className={ui.input}
          style={{ width: "64px" }}
          aria-label="Unit"
          placeholder="h"
          value={newUnit}
          onChange={(e) => setNewUnit(e.target.value)}
        />
        <select
          className={ui.input}
          value={newVisibility}
          onChange={(e) => setNewVisibility(e.target.value as Visibility)}
          aria-label="Visibility"
        >
          <option value="private">Private</option>
          <option value="household">Household</option>
        </select>
        <div className={s.swatchRow} role="radiogroup" aria-label="Tracker colour">
          {COLOURS.map((hex) => (
            <button
              key={hex}
              type="button"
              className={s.swatch}
              style={{ backgroundColor: hex }}
              data-active={newColour === hex}
              aria-label={`Colour ${hex}`}
              onClick={() => setNewColour(hex)}
            />
          ))}
        </div>
        <button
          type="submit"
          className={ui.primaryBtn}
          disabled={!newName.trim() || createTracker.isPending}
        >
          <Plus size={14} /> Add Tracker
        </button>
      </form>

      {trackersQuery.isLoading ? (
        <div className={ui.emptyState}>Loading trackers…</div>
      ) : trackers.length === 0 ? (
        <div className={ui.emptyState} style={{ marginTop: "16px" }}>
          <Clock size={18} style={{ verticalAlign: "-4px", marginRight: "6px" }} />
          Create your first tracker above to start logging hours.
        </div>
      ) : (
        <div className={s.grid}>
          {trackers.map((t) => (
            <button
              key={t.id}
              type="button"
              className={s.trackerCard}
              onClick={() => setSelectedId(t.id)}
            >
              <div className={s.trackerCardTop}>
                <div className={s.trackerNameRow}>
                  <span
                    className={s.colourDot}
                    style={t.colour ? { backgroundColor: t.colour } : undefined}
                  />
                  <span className={s.trackerName}>{t.name}</span>
                </div>
                {t.visibility === "private" ? (
                  <Lock size={13} opacity={0.6} />
                ) : (
                  <Users size={13} opacity={0.6} />
                )}
              </div>
              <div className={s.trackerTotal}>
                {t.month_total} {t.unit}
              </div>
              <div className={s.trackerSub}>Logged this month</div>
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

function TrackerDetail({
  tracker,
  onBack,
  onDeleted,
}: {
  tracker: TimeTracker;
  onBack: () => void;
  onDeleted: () => void;
}) {
  const qc = useQueryClient();
  const today = todayIsoDate();
  const [selectedDate, setSelectedDate] = useState(today);
  const [noteDraft, setNoteDraft] = useState("");
  const [bulkStart, setBulkStart] = useState(shiftIso(today, -6));
  const [bulkEnd, setBulkEnd] = useState(today);
  const [bulkHours, setBulkHours] = useState("1");
  const [bulkNote, setBulkNote] = useState("");
  const [skipWeekends, setSkipWeekends] = useState(true);
  const [feedback, setFeedback] = useState("");
  const [confirmDelete, setConfirmDelete] = useState(false);
  const fileRef = useRef<HTMLInputElement>(null);

  const rangeStart = shiftIso(today, -30);
  const weekDays = useMemo(
    () => Array.from({ length: 7 }, (_, i) => shiftIso(today, i - 6)),
    [today],
  );

  const entriesQuery = useQuery({
    queryKey: ["time-entries", tracker.id, rangeStart, today],
    queryFn: async () => {
      const { data, error } = await api.GET("/time-trackers/{tracker_id}/entries", {
        params: {
          path: { tracker_id: tracker.id },
          query: { start: rangeStart, end: today },
        },
      });
      if (error) throw error;
      return data;
    },
  });

  const entries = entriesQuery.data ?? [];
  const byDate = useMemo(() => new Map(entries.map((e) => [e.entry_date, e])), [entries]);
  const currentEntry = byDate.get(selectedDate);
  const currentHours = currentEntry?.hours ?? 0;

  useEffect(() => {
    setNoteDraft(currentEntry?.note ?? "");
  }, [selectedDate, currentEntry?.note]);

  const invalidate = () => {
    void qc.invalidateQueries({ queryKey: ["time-entries", tracker.id] });
    void qc.invalidateQueries({ queryKey: ["time-trackers"] });
  };

  const saveEntry = useMutation({
    mutationFn: async (args: { date: string; hours: number; note: string }) => {
      const { error } = await api.PUT("/time-trackers/{tracker_id}/entries/{entry_date}", {
        params: { path: { tracker_id: tracker.id, entry_date: args.date } },
        body: { hours: Math.max(0, args.hours), note: args.note },
      });
      if (error) throw error;
    },
    onSuccess: invalidate,
  });

  const bulkFill = useMutation({
    mutationFn: async () => {
      const { data, error } = await api.POST("/time-trackers/{tracker_id}/entries/bulk", {
        params: { path: { tracker_id: tracker.id } },
        body: {
          start_date: bulkStart,
          end_date: bulkEnd,
          hours: Math.max(0, Number(bulkHours) || 0),
          note: bulkNote,
          skip_weekends: skipWeekends,
        },
      });
      if (error) throw error;
      return data;
    },
    onSuccess: (res) => {
      setFeedback(`Updated ${res?.updated_days ?? 0} day(s).`);
      invalidate();
    },
  });

  const deleteTracker = useMutation({
    mutationFn: async () => {
      const { error } = await api.DELETE("/time-trackers/{tracker_id}", {
        params: { path: { tracker_id: tracker.id } },
      });
      if (error) throw error;
    },
    onSuccess: onDeleted,
  });

  function adjustHours(delta: number) {
    const next = Math.max(0, Math.round((currentHours + delta) * 100) / 100);
    saveEntry.mutate({ date: selectedDate, hours: next, note: noteDraft });
  }

  async function handleExportXlsx() {
    const range = lastFullMonthRange();
    try {
      const savedName = await downloadAuthedFile(
        `/time-trackers/${tracker.id}/export.xlsx?start=${range.start}&end=${range.end}&label=${encodeURIComponent(range.label)}`,
        `${tracker.name}-${range.label}.xlsx`,
      );
      setFeedback(
        isNativeAndroid()
          ? `Saved ${savedName} to Downloads.`
          : `Exported ${range.label} Excel report.`,
      );
    } catch {
      setFeedback("Export failed.");
    }
  }

  async function handleExportJson() {
    try {
      const savedName = await downloadAuthedFile(
        `/time-trackers/${tracker.id}/export.json`,
        `${tracker.name}-backup.json`,
      );
      setFeedback(
        isNativeAndroid() ? `Saved ${savedName} to Downloads.` : "Downloaded JSON backup.",
      );
    } catch {
      setFeedback("Backup download failed.");
    }
  }

  async function handleImportJson(e: ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    try {
      const text = await file.text();
      const parsed = JSON.parse(text);
      const rawItems = Array.isArray(parsed)
        ? parsed
        : parsed && typeof parsed === "object" && Array.isArray(parsed.entries)
          ? parsed.entries
          : null;
      if (!rawItems) throw new Error("Expected JSON array or { entries: [...] }");
      const normalized = rawItems.map((item: Record<string, unknown>) => ({
        date: String(item.date ?? ""),
        hours: Number(item.hours ?? 0),
        note: typeof item.note === "string" ? item.note : undefined,
      }));
      const { data, error } = await api.POST("/time-trackers/{tracker_id}/entries/import", {
        params: { path: { tracker_id: tracker.id } },
        body: normalized,
      });
      if (error) throw error;
      setFeedback(`Imported ${data?.imported_count ?? 0} entries.`);
      invalidate();
    } catch {
      setFeedback("Could not import JSON file (expected array of {date, hours, note}).");
    } finally {
      e.target.value = "";
    }
  }

  return (
    <div>
      <header className={s.header}>
        <div>
          <button
            type="button"
            className={ui.pill}
            style={{
              marginBottom: "8px",
              display: "inline-flex",
              alignItems: "center",
              gap: "5px",
            }}
            onClick={onBack}
          >
            <ArrowLeft size={13} /> All Trackers
          </button>
          <h1 className={ui.title} style={{ display: "flex", alignItems: "center", gap: "10px" }}>
            <span
              className={s.colourDot}
              style={{
                width: "12px",
                height: "12px",
                ...(tracker.colour ? { backgroundColor: tracker.colour } : {}),
              }}
            />
            {tracker.name}
          </h1>
          <p className={ui.subtitle}>
            {tracker.month_total} {tracker.unit} logged this month
          </p>
        </div>
        <button
          type="button"
          className={ui.pill}
          style={{ color: "#b83b32" }}
          onClick={() => setConfirmDelete(true)}
        >
          <Trash2 size={13} /> Delete
        </button>
      </header>

      <div className={s.weekStrip}>
        {weekDays.map((iso) => {
          const hrs = byDate.get(iso)?.hours ?? 0;
          return (
            <button
              key={iso}
              type="button"
              className={s.dayPill}
              data-active={iso === selectedDate}
              onClick={() => setSelectedDate(iso)}
            >
              <span>{formatDayShort(iso)}</span>
              <span className={s.dayPillVal}>{hrs > 0 ? hrs : "–"}</span>
            </button>
          );
        })}
      </div>

      <section className={s.quickCard}>
        <div className={s.dayNavRow}>
          <button
            type="button"
            className={ui.pill}
            onClick={() => setSelectedDate(shiftIso(selectedDate, -1))}
            aria-label="Previous day"
          >
            <ChevronLeft size={14} />
          </button>
          <strong>
            {selectedDate === today
              ? `Today · ${formatDayFull(selectedDate)}`
              : formatDayFull(selectedDate)}
          </strong>
          <button
            type="button"
            className={ui.pill}
            onClick={() => setSelectedDate(shiftIso(selectedDate, 1))}
            aria-label="Next day"
          >
            <ChevronRight size={14} />
          </button>
        </div>

        <div className={s.hoursHero}>
          <span>{currentHours}</span>
          <span style={{ fontSize: "16px", fontWeight: 500, opacity: 0.7 }}>{tracker.unit}</span>
        </div>

        <div className={s.quickBtns}>
          {QUICK_DELTAS.map((d) => (
            <button key={d} type="button" className={s.quickBtn} onClick={() => adjustHours(d)}>
              {d > 0 ? `+${d}` : d} {tracker.unit}
            </button>
          ))}
        </div>

        <div className={s.formRow}>
          <input
            className={ui.input}
            style={{ flex: 1 }}
            placeholder="Optional note for this day…"
            value={noteDraft}
            onChange={(e) => setNoteDraft(e.target.value)}
            onBlur={() => {
              if (noteDraft !== (currentEntry?.note ?? "")) {
                saveEntry.mutate({ date: selectedDate, hours: currentHours, note: noteDraft });
              }
            }}
          />
          <button
            type="button"
            className={ui.primaryBtn}
            onClick={() =>
              saveEntry.mutate({ date: selectedDate, hours: currentHours, note: noteDraft })
            }
          >
            Save
          </button>
        </div>
      </section>

      <section className={s.sectionCard}>
        <h2 className={s.sectionTitle}>Bulk Fill Range</h2>
        <div className={s.formRow}>
          <input
            type="date"
            className={ui.input}
            value={bulkStart}
            onChange={(e) => setBulkStart(e.target.value)}
          />
          <span>to</span>
          <input
            type="date"
            className={ui.input}
            value={bulkEnd}
            onChange={(e) => setBulkEnd(e.target.value)}
          />
          <input
            type="number"
            step="0.25"
            min="0"
            className={ui.input}
            style={{ width: "80px" }}
            value={bulkHours}
            onChange={(e) => setBulkHours(e.target.value)}
            aria-label="Hours per day"
          />
          <input
            className={ui.input}
            style={{ flex: "1 1 140px" }}
            placeholder="Note (optional)"
            value={bulkNote}
            onChange={(e) => setBulkNote(e.target.value)}
          />
          <label
            style={{ display: "inline-flex", alignItems: "center", gap: "6px", fontSize: "13px" }}
          >
            <input
              type="checkbox"
              checked={skipWeekends}
              onChange={(e) => setSkipWeekends(e.target.checked)}
            />
            Skip weekends
          </label>
          <button
            type="button"
            className={ui.primaryBtn}
            disabled={bulkFill.isPending}
            onClick={() => bulkFill.mutate()}
          >
            Apply
          </button>
        </div>
      </section>

      <section className={s.sectionCard}>
        <h2 className={s.sectionTitle}>Export &amp; Import</h2>
        <div className={s.formRow}>
          <button type="button" className={ui.pill} onClick={() => void handleExportXlsx()}>
            <Download size={13} /> Export Last Month (.xlsx)
          </button>
          <button type="button" className={ui.pill} onClick={() => void handleExportJson()}>
            <Download size={13} /> Backup JSON
          </button>
          <button type="button" className={ui.pill} onClick={() => fileRef.current?.click()}>
            <Upload size={13} /> Import JSON
          </button>
          <input
            ref={fileRef}
            type="file"
            accept="application/json,.json"
            style={{ display: "none" }}
            onChange={(e) => void handleImportJson(e)}
          />
          {feedback && <span className={s.statusMsg}>{feedback}</span>}
        </div>
      </section>

      <section>
        <h2 className={s.sectionTitle} style={{ marginBottom: "8px" }}>
          Recent Entries (30 days)
        </h2>
        <div className={s.entryList}>
          {entries.length === 0 ? (
            <div className={ui.emptyState}>No entries logged in the last 30 days.</div>
          ) : (
            entries.map((entry) => (
              <button
                key={entry.id}
                type="button"
                className={s.entryRow}
                onClick={() => setSelectedDate(entry.entry_date)}
              >
                <div>
                  <div style={{ fontSize: "13px", fontWeight: 600 }}>
                    {formatDayFull(entry.entry_date)}
                  </div>
                  {entry.note && <div style={{ fontSize: "12px", opacity: 0.7 }}>{entry.note}</div>}
                </div>
                <strong style={{ fontVariantNumeric: "tabular-nums" }}>
                  {entry.hours} {tracker.unit}
                </strong>
              </button>
            ))
          )}
        </div>
      </section>

      {confirmDelete && (
        <ConfirmDialog
          title="Delete time tracker?"
          message={`"${tracker.name}" and all logged entries will be permanently deleted.`}
          isPending={deleteTracker.isPending}
          onCancel={() => setConfirmDelete(false)}
          onConfirm={() => deleteTracker.mutate()}
        />
      )}
    </div>
  );
}
