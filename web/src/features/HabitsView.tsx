import { useMutation, useQueries, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Bell,
  Check,
  ChevronDown,
  ChevronUp,
  Flame,
  Lock,
  Minus,
  Pencil,
  Plus,
  Trash2,
  Users,
  X,
} from "lucide-react";
import { type FormEvent, useState } from "react";
import {
  api,
  type HabitLogStatus,
  type HabitResponse,
  type HabitStatsResponse,
  todayIsoDate,
  type Visibility,
} from "../api/client";
import { ConfirmDialog } from "../components/ConfirmDialog";
import { getHabitReminderTimes, HabitEditorModal } from "../components/HabitEditorModal";
import * as ui from "../components/ui.css";
import { playHabitCompleteSound } from "../theme/sound";
import * as s from "./HabitsView.css";

function last7DaysIso(
  todayIso: string,
): { iso: string; label: string; dayNum: number; isToday: boolean }[] {
  const [y, m, d] = todayIso.split("-").map(Number);
  const result = [];
  for (let i = 6; i >= 0; i--) {
    const dt = new Date(Date.UTC(y, m - 1, d - i));
    result.push({
      iso: dt.toISOString().slice(0, 10),
      label: dt.toLocaleDateString(undefined, { weekday: "short", timeZone: "UTC" }).slice(0, 2),
      dayNum: dt.getUTCDate(),
      isToday: i === 0,
    });
  }
  return result;
}

function HabitCard({
  habit,
  stats,
  onEdit,
}: {
  habit: HabitResponse;
  stats: HabitStatsResponse | undefined;
  onEdit: (habit: HabitResponse) => void;
}) {
  const qc = useQueryClient();
  const today = todayIsoDate();
  const [expanded, setExpanded] = useState(false);
  const [justPulsed, setJustPulsed] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const reminderTimes = getHabitReminderTimes(habit);

  const todayEntry = stats?.heatmap.find((entry) => entry.date === today);
  const todayStatus = justPulsed ? "done" : (todayEntry?.status ?? null);

  const logToday = useMutation({
    mutationFn: async (status: HabitLogStatus) => {
      const { error } = await api.POST("/habits/{habit_id}/logs", {
        params: { path: { habit_id: habit.id } },
        body: { log_date: today, status, value: status === "done" ? "1" : "0" },
      });
      if (error) throw error;
    },
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["habit-stats", habit.id] });
    },
  });

  function handleDoneClick() {
    playHabitCompleteSound();
    setJustPulsed(true);
    logToday.mutate("done");
    window.setTimeout(() => setJustPulsed(false), 520);
  }

  const deleteHabit = useMutation({
    mutationFn: async () => {
      const { error } = await api.DELETE("/habits/{habit_id}", {
        params: { path: { habit_id: habit.id } },
      });
      if (error) throw error;
    },
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["habits"] });
    },
  });

  return (
    <div className={s.habitCard}>
      <div className={s.cardMain}>
        <button
          type="button"
          className={s.checkCircle}
          data-status={todayStatus ?? ""}
          data-pulse={justPulsed}
          aria-label={`Mark ${habit.name} done today`}
          onClick={handleDoneClick}
        >
          {todayStatus === "done" && (
            <span className={s.checkIcon}>
              <Check size={14} strokeWidth={3} />
            </span>
          )}
          {todayStatus === "skipped" && <Minus size={13} strokeWidth={2.5} />}
          {todayStatus === "missed" && <X size={13} strokeWidth={2.5} />}
        </button>

        <div
          className={s.cardBody}
          role="button"
          tabIndex={0}
          style={{ cursor: "pointer" }}
          onClick={() => onEdit(habit)}
          onKeyDown={(e) => {
            if (e.key === "Enter" || e.key === " ") {
              e.preventDefault();
              onEdit(habit);
            }
          }}
        >
          <div className={s.nameRow}>
            <h3 className={s.habitName} title={habit.name}>
              {habit.name}
            </h3>
            {habit.visibility === "private" ? (
              <span className={s.lockIcon} title="Private">
                <Lock size={11} />
              </span>
            ) : (
              <span className={s.lockIcon} title="Shared with household">
                <Users size={11} />
              </span>
            )}
          </div>
          {reminderTimes.length > 0 && (
            <div style={{ display: "flex", flexWrap: "wrap", gap: "4px", marginTop: "2px" }}>
              {reminderTimes.map((time) => (
                <span key={time} className={ui.badgeMuted}>
                  <Bell size={10} /> {time}
                </span>
              ))}
            </div>
          )}
          {stats && (
            <div className={s.statsRow}>
              <span className={s.streakBadge} data-bump={justPulsed}>
                <Flame size={11} /> <strong className={s.statVal}>{stats.current_streak}</strong>
              </span>
              <span>
                Best <strong className={s.statVal}>{stats.longest_streak}</strong>
              </span>
              <span>
                <strong className={s.statVal}>{Math.round(stats.completion_rate * 100)}%</strong>
              </span>
            </div>
          )}
        </div>
      </div>

      {expanded && stats && stats.heatmap.length > 0 && (
        <div className={s.heatmap}>
          {stats.heatmap.slice(-28).map((entry) => (
            <span
              key={entry.date}
              className={s.heatDot}
              data-status={entry.status}
              title={`${entry.date}: ${entry.status}`}
            />
          ))}
        </div>
      )}

      <div className={s.cardFooter}>
        <div className={s.miniActions}>
          <button
            type="button"
            className={s.textBtn}
            data-active={todayStatus === "skipped"}
            onClick={() => logToday.mutate("skipped")}
          >
            Skip
          </button>
          <button
            type="button"
            className={s.textBtn}
            data-active={todayStatus === "missed"}
            onClick={() => logToday.mutate("missed")}
          >
            Miss
          </button>
        </div>
        <div className={s.miniActions}>
          {stats && stats.heatmap.length > 0 && (
            <button
              type="button"
              className={s.textBtn}
              aria-expanded={expanded}
              onClick={() => setExpanded((v) => !v)}
            >
              History
              {expanded ? <ChevronUp size={12} /> : <ChevronDown size={12} />}
            </button>
          )}
          <button
            type="button"
            className={s.textBtn}
            onClick={() => onEdit(habit)}
            aria-label={`Edit ${habit.name}`}
          >
            <Pencil size={12} />
            Edit
          </button>
          <button
            type="button"
            className={s.delBtn}
            onClick={() => setConfirmDelete(true)}
            aria-label={`Delete ${habit.name}`}
          >
            <Trash2 size={13} />
          </button>
        </div>
      </div>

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

export function HabitsView() {
  const qc = useQueryClient();
  const today = todayIsoDate();
  const [name, setName] = useState("");
  const [visibility, setVisibility] = useState<Visibility>("private");
  const [editingHabit, setEditingHabit] = useState<HabitResponse | null>(null);

  const habitsQuery = useQuery({
    queryKey: ["habits"],
    queryFn: async () => {
      const { data, error } = await api.GET("/habits");
      if (error) throw error;
      return data;
    },
  });

  const habits = habitsQuery.data ?? [];

  const statsQueries = useQueries({
    queries: habits.map((habit) => ({
      queryKey: ["habit-stats", habit.id],
      queryFn: async () => {
        const { data, error } = await api.GET("/habits/{habit_id}/stats", {
          params: { path: { habit_id: habit.id }, query: { as_of: today } },
        });
        if (error) throw error;
        return data;
      },
    })),
  });

  const createHabit = useMutation({
    mutationFn: async () => {
      const { error } = await api.POST("/habits", {
        body: {
          name: name.trim(),
          visibility,
          kind: "positive",
          target_type: "boolean",
        },
      });
      if (error) throw error;
    },
    onSuccess: () => {
      setName("");
      void qc.invalidateQueries({ queryKey: ["habits"] });
    },
  });

  function handleSubmit(e: FormEvent) {
    e.preventDefault();
    if (!name.trim() || createHabit.isPending) return;
    createHabit.mutate();
  }

  const days = last7DaysIso(today);

  return (
    <div>
      <header className={ui.pageHeader}>
        <div>
          <h1 className={ui.title}>Habits</h1>
          <p className={ui.subtitle}>Private by default — your spouse never sees private habits.</p>
        </div>
      </header>

      {habits.length > 0 && (
        <div className={s.weekStrip} aria-label="Last 7 days progress">
          {days.map((day) => {
            const doneCount = statsQueries.reduce((acc, q) => {
              const entry = q.data?.heatmap.find((e) => e.date === day.iso);
              return acc + (entry?.status === "done" ? 1 : 0);
            }, 0);
            const allDone = habits.length > 0 && doneCount === habits.length;
            return (
              <div key={day.iso} className={s.weekDay}>
                <span className={s.weekLabel} data-today={day.isToday}>
                  {day.label}
                </span>
                <span
                  className={s.weekCircle}
                  data-today={day.isToday}
                  data-complete={allDone}
                  title={`${day.iso}: ${doneCount}/${habits.length} done`}
                >
                  {day.dayNum}
                </span>
              </div>
            );
          })}
        </div>
      )}

      <form className={s.composerBar} onSubmit={handleSubmit}>
        <span className={s.plusIcon} aria-hidden="true">
          <Plus size={16} />
        </span>
        <input
          className={s.composerInput}
          placeholder="Add habit..."
          aria-label="New habit name"
          value={name}
          onChange={(e) => setName(e.target.value)}
          disabled={createHabit.isPending}
        />
        <button
          type="button"
          className={s.visToggle}
          data-household={visibility === "household"}
          onClick={() => setVisibility((v) => (v === "private" ? "household" : "private"))}
          title="Toggle privacy"
        >
          {visibility === "private" ? <Lock size={11} /> : <Users size={11} />}
          {visibility === "private" ? "Private" : "Household"}
        </button>
      </form>

      {habitsQuery.isLoading ? (
        <div className={ui.emptyState}>Loading habits…</div>
      ) : habits.length === 0 ? (
        <div className={`${ui.card} ${ui.emptyState}`}>
          No habits yet. Type a name above and press Enter to start tracking.
        </div>
      ) : (
        <div className={s.grid}>
          {habits.map((habit, idx) => (
            <HabitCard
              key={habit.id}
              habit={habit}
              stats={statsQueries[idx]?.data}
              onEdit={setEditingHabit}
            />
          ))}
        </div>
      )}

      {editingHabit && (
        <HabitEditorModal habit={editingHabit} onClose={() => setEditingHabit(null)} />
      )}
    </div>
  );
}
