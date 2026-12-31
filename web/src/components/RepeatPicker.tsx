import type { components } from "../api/schema";
import * as s from "./TaskEditorModal.css";

export type RepeatRule = components["schemas"]["TaskRepeatRule"];

const WEEKDAYS: { day: number; short: string; label: string }[] = [
  { day: 0, short: "M", label: "Mon" },
  { day: 1, short: "T", label: "Tue" },
  { day: 2, short: "W", label: "Wed" },
  { day: 3, short: "T", label: "Thu" },
  { day: 4, short: "F", label: "Fri" },
  { day: 5, short: "S", label: "Sat" },
  { day: 6, short: "S", label: "Sun" },
];

export function formatRepeatRule(rule: RepeatRule | null | undefined): string | null {
  if (!rule) return null;
  if (rule.freq === "daily") return "Daily";
  if (rule.freq === "weekly") return "Weekly";
  const days = [...new Set(rule.days ?? [])].sort((a, b) => a - b);
  if (days.length === 0) return "Weekly";
  if (days.length === 7) return "Daily";
  if (days.length === 5 && days.every((d, i) => d === i)) return "Weekdays";
  if (days.length === 2 && days[0] === 5 && days[1] === 6) return "Weekends";
  return days
    .map((d) => WEEKDAYS[d]?.label ?? "")
    .filter(Boolean)
    .join(", ");
}

interface RepeatPickerProps {
  value: RepeatRule | null;
  onChange: (next: RepeatRule | null) => void;
}

export function RepeatPicker({ value, onChange }: RepeatPickerProps) {
  const mode = value?.freq ?? "none";
  const selectedDays = value?.freq === "weekdays" ? (value.days ?? []) : [];

  function setMode(next: "none" | "daily" | "weekly" | "weekdays") {
    if (next === "none") {
      onChange(null);
    } else if (next === "daily") {
      onChange({ freq: "daily", days: [] });
    } else if (next === "weekly") {
      onChange({ freq: "weekly", days: [] });
    } else {
      const defaults = selectedDays.length > 0 ? selectedDays : [0, 1, 2, 3, 4];
      onChange({ freq: "weekdays", days: defaults });
    }
  }

  function toggleDay(day: number) {
    const has = selectedDays.includes(day);
    const nextDays = has
      ? selectedDays.filter((d) => d !== day)
      : [...selectedDays, day].sort((a, b) => a - b);
    if (nextDays.length === 0) return;
    onChange({ freq: "weekdays", days: nextDays });
  }

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "8px" }}>
      <div className={s.visRow} role="group" aria-label="Repeat frequency">
        {(
          [
            { id: "none", label: "None" },
            { id: "daily", label: "Daily" },
            { id: "weekly", label: "Weekly" },
            { id: "weekdays", label: "Custom" },
          ] as const
        ).map((opt) => (
          <button
            key={opt.id}
            type="button"
            className={s.visBtn}
            data-active={mode === opt.id}
            onClick={() => setMode(opt.id)}
          >
            {opt.label}
          </button>
        ))}
      </div>

      {mode === "weekdays" && (
        <div
          role="group"
          aria-label="Repeat weekdays"
          style={{
            display: "grid",
            gridTemplateColumns: "repeat(7, 1fr)",
            gap: "6px",
          }}
        >
          {WEEKDAYS.map((wd) => {
            const active = selectedDays.includes(wd.day);
            return (
              <button
                key={wd.day}
                type="button"
                className={s.visBtn}
                data-active={active}
                title={wd.label}
                aria-label={wd.label}
                aria-pressed={active}
                onClick={() => toggleDay(wd.day)}
                style={{ padding: "7px 0", justifyContent: "center" }}
              >
                {wd.short}
              </button>
            );
          })}
        </div>
      )}
    </div>
  );
}
