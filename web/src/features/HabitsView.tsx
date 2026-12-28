import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Flame, Lock, Plus, Trash2, Users } from "lucide-react";
import { type FormEvent, useState } from "react";
import {
  api,
  type HabitLogStatus,
  type HabitResponse,
  todayIsoDate,
  type Visibility,
} from "../api/client";
import * as ui from "../components/ui.css";
import * as s from "./HabitsView.css";

function HabitCard({ habit }: { habit: HabitResponse }) {
  const qc = useQueryClient();
  const today = todayIsoDate();

  const statsQuery = useQuery({
    queryKey: ["habit-stats", habit.id],
    queryFn: async () => {
      const { data, error } = await api.GET("/habits/{habit_id}/stats", {
        params: { path: { habit_id: habit.id }, query: { as_of: today } },
      });
      if (error) throw error;
      return data;
    },
  });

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

  const stats = statsQuery.data;

  return (
    <div className={s.habitCard}>
      <div className={s.cardTop}>
        <div>
          <h3 className={s.habitName}>{habit.name}</h3>
          <span className={ui.badgeMuted}>
            {habit.visibility === "private" ? (
              <>
                <Lock size={10} /> Private
              </>
            ) : (
              <>
                <Users size={10} /> Household
              </>
            )}
          </span>
        </div>
        <button
          type="button"
          className={ui.ghostBtn}
          onClick={() => deleteHabit.mutate()}
          aria-label={`Delete ${habit.name}`}
        >
          <Trash2 size={13} />
        </button>
      </div>

      {stats && (
        <>
          <div className={s.statsRow}>
            <span>
              <Flame size={12} style={{ verticalAlign: "-1px" }} />{" "}
              <strong className={s.statVal}>{stats.current_streak}</strong> streak
            </span>
            <span>
              Best <strong className={s.statVal}>{stats.longest_streak}</strong>
            </span>
            <span>
              <strong className={s.statVal}>
                {Math.round(stats.completion_rate * 100)}%
              </strong>
            </span>
          </div>
          {stats.heatmap.length > 0 && (
            <div className={s.heatmap}>
              {stats.heatmap.slice(-21).map((entry) => (
                <span
                  key={entry.date}
                  className={s.heatDot}
                  data-status={entry.status}
                  title={`${entry.date}: ${entry.status}`}
                />
              ))}
            </div>
          )}
        </>
      )}

      <div className={s.actions}>
        <button
          type="button"
          className={ui.primaryBtn}
          onClick={() => logToday.mutate("done")}
        >
          Done today
        </button>
        <button
          type="button"
          className={ui.ghostBtn}
          onClick={() => logToday.mutate("skipped")}
        >
          Skip
        </button>
        <button
          type="button"
          className={ui.ghostBtn}
          onClick={() => logToday.mutate("missed")}
        >
          Miss
        </button>
      </div>
    </div>
  );
}

export function HabitsView() {
  const qc = useQueryClient();
  const [name, setName] = useState("");
  const [visibility, setVisibility] = useState<Visibility>("private");

  const habitsQuery = useQuery({
    queryKey: ["habits"],
    queryFn: async () => {
      const { data, error } = await api.GET("/habits");
      if (error) throw error;
      return data;
    },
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
    if (!name.trim()) return;
    createHabit.mutate();
  }

  const habits = habitsQuery.data ?? [];

  return (
    <div>
      <header className={ui.pageHeader}>
        <div>
          <h1 className={ui.title}>Habits</h1>
          <p className={ui.subtitle}>
            Private by default — your spouse never sees private habits.
          </p>
        </div>
      </header>

      <form className={`${ui.card} ${s.composer}`} onSubmit={handleSubmit}>
        <input
          className={`${ui.input} ${s.composerName}`}
          placeholder="New habit..."
          value={name}
          onChange={(e) => setName(e.target.value)}
        />
        <select
          className={ui.input}
          value={visibility}
          onChange={(e) => setVisibility(e.target.value as Visibility)}
          aria-label="Habit visibility"
        >
          <option value="private">Private</option>
          <option value="household">Household</option>
        </select>
        <button
          type="submit"
          className={ui.primaryBtn}
          disabled={!name.trim() || createHabit.isPending}
        >
          <Plus size={15} />
          Add habit
        </button>
      </form>

      {habitsQuery.isLoading ? (
        <div className={ui.emptyState}>Loading habits…</div>
      ) : habits.length === 0 ? (
        <div className={`${ui.card} ${ui.emptyState}`}>
          No habits yet. Add one above to start tracking streaks.
        </div>
      ) : (
        <div className={s.grid}>
          {habits.map((habit) => (
            <HabitCard key={habit.id} habit={habit} />
          ))}
        </div>
      )}
    </div>
  );
}
