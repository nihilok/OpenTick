import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Bell, Lock, Plus, Trash2, Users, X } from "lucide-react";
import { type FormEvent, useEffect, useState } from "react";
import { api, type HabitResponse, type Visibility } from "../api/client";
import { ConfirmDialog } from "./ConfirmDialog";
import * as s from "./TaskEditorModal.css";
import * as ui from "./ui.css";

export function getHabitReminderTimes(habit: HabitResponse): string[] {
  const cfg = habit.frequency_config;
  if (!cfg || typeof cfg !== "object") return [];
  const raw = (cfg as Record<string, unknown>).reminder_times;
  if (!Array.isArray(raw)) return [];
  return [
    ...new Set(raw.filter((v): v is string => typeof v === "string" && /^\d{2}:\d{2}$/.test(v))),
  ].sort();
}

interface HabitEditorModalProps {
  habit: HabitResponse;
  onClose: () => void;
}

export function HabitEditorModal({ habit, onClose }: HabitEditorModalProps) {
  const qc = useQueryClient();
  const [name, setName] = useState(habit.name);
  const [visibility, setVisibility] = useState<Visibility>(habit.visibility);
  const [reminderTimes, setReminderTimes] = useState<string[]>(() => getHabitReminderTimes(habit));
  const [newTime, setNewTime] = useState("08:00");
  const [confirmDelete, setConfirmDelete] = useState(false);

  useEffect(() => {
    function onKey(e: KeyboardEvent) {
      if (e.key === "Escape") onClose();
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  const saveHabit = useMutation({
    mutationFn: async () => {
      const existingConfig =
        habit.frequency_config && typeof habit.frequency_config === "object"
          ? { ...(habit.frequency_config as Record<string, unknown>) }
          : { type: "daily" };
      const sortedTimes = [...new Set(reminderTimes)].sort();
      const nextConfig = {
        ...existingConfig,
        reminder_times: sortedTimes,
      };
      const { error } = await api.PATCH("/habits/{habit_id}", {
        params: { path: { habit_id: habit.id } },
        body: {
          name: name.trim(),
          visibility,
          frequency_config: nextConfig,
        },
      });
      if (error) throw error;
    },
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["habits"] });
      onClose();
    },
  });

  const deleteHabit = useMutation({
    mutationFn: async () => {
      const { error } = await api.DELETE("/habits/{habit_id}", {
        params: { path: { habit_id: habit.id } },
      });
      if (error) throw error;
    },
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["habits"] });
      onClose();
    },
  });

  function addReminderTime() {
    if (!/^\d{2}:\d{2}$/.test(newTime)) return;
    if (reminderTimes.includes(newTime)) return;
    setReminderTimes((prev) => [...prev, newTime].sort());
  }

  function removeReminderTime(time: string) {
    setReminderTimes((prev) => prev.filter((t) => t !== time));
  }

  function handleSubmit(e: FormEvent) {
    e.preventDefault();
    if (!name.trim() || saveHabit.isPending) return;
    saveHabit.mutate();
  }

  return (
    <div
      className={s.backdrop}
      role="presentation"
      onMouseDown={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <form
        className={s.sheet}
        role="dialog"
        aria-modal="true"
        aria-label="Edit habit"
        onSubmit={handleSubmit}
      >
        <div className={s.header}>
          <h2 className={s.heading}>Edit habit</h2>
          <button type="button" className={s.closeBtn} onClick={onClose} aria-label="Close">
            <X size={17} />
          </button>
        </div>

        <label className={s.field}>
          <span className={s.label}>Habit name</span>
          <input
            className={s.input}
            value={name}
            onChange={(e) => setName(e.target.value)}
            required
          />
        </label>

        <div className={s.field}>
          <span className={s.label}>Daily reminders</span>
          <div style={{ display: "flex", gap: "8px" }}>
            <input
              type="time"
              className={s.input}
              value={newTime}
              onChange={(e) => setNewTime(e.target.value)}
              aria-label="Reminder time"
            />
            <button
              type="button"
              className={ui.ghostBtn}
              onClick={addReminderTime}
              style={{ flexShrink: 0, display: "inline-flex", alignItems: "center", gap: "4px" }}
            >
              <Plus size={14} /> Add
            </button>
          </div>
          {reminderTimes.length === 0 ? (
            <p className={s.syncHint}>No daily alerts set yet.</p>
          ) : (
            <div style={{ display: "flex", flexWrap: "wrap", gap: "6px", marginTop: "4px" }}>
              {reminderTimes.map((time) => (
                <span
                  key={time}
                  className={ui.badgeMuted}
                  style={{
                    display: "inline-flex",
                    alignItems: "center",
                    gap: "5px",
                    padding: "4px 8px",
                  }}
                >
                  <Bell size={11} />
                  {time}
                  <button
                    type="button"
                    onClick={() => removeReminderTime(time)}
                    aria-label={`Remove ${time} reminder`}
                    style={{
                      border: "none",
                      background: "transparent",
                      color: "inherit",
                      cursor: "pointer",
                      padding: 0,
                      display: "inline-flex",
                      alignItems: "center",
                    }}
                  >
                    <X size={11} />
                  </button>
                </span>
              ))}
            </div>
          )}
        </div>

        <div className={s.field}>
          <span className={s.label}>Visibility</span>
          <div className={s.visRow}>
            <button
              type="button"
              className={s.visBtn}
              data-active={visibility === "private"}
              onClick={() => setVisibility("private")}
            >
              <Lock size={13} /> Private
            </button>
            <button
              type="button"
              className={s.visBtn}
              data-active={visibility === "household"}
              onClick={() => setVisibility("household")}
            >
              <Users size={13} /> Household
            </button>
          </div>
        </div>

        <p className={s.syncHint}>Editing a habit keeps your streak and check-in history intact.</p>

        <div className={s.footer}>
          <button
            type="button"
            className={s.deleteBtn}
            onClick={() => setConfirmDelete(true)}
            disabled={deleteHabit.isPending}
          >
            <Trash2 size={14} />
            Delete
          </button>
          <div className={s.footerRight}>
            <button type="button" className={ui.ghostBtn} onClick={onClose}>
              Cancel
            </button>
            <button
              type="submit"
              className={ui.primaryBtn}
              disabled={!name.trim() || saveHabit.isPending}
            >
              Save
            </button>
          </div>
        </div>
      </form>

      {confirmDelete && (
        <ConfirmDialog
          title="Delete habit?"
          message={`"${habit.name}" and its entire streak and check-in history will be permanently deleted.`}
          isPending={deleteHabit.isPending}
          onCancel={() => setConfirmDelete(false)}
          onConfirm={() => deleteHabit.mutate()}
        />
      )}
    </div>
  );
}
