import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Pause, Play, RotateCcw, SkipForward } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { api, todayIsoDate } from "../api/client";
import * as ui from "../components/ui.css";
import { playTaskCompleteSound } from "../theme/sound";
import * as s from "./FocusView.css";

type FocusPhase = "focus" | "short" | "long";

interface FocusConfig {
  focusMinutes: number;
  shortMinutes: number;
  longMinutes: number;
  autoLogTracker: boolean;
}

const CONFIG_KEY = "opentick.focus_config";
const COUNT_KEY = "opentick.focus_sessions";
const DEFAULT_CONFIG: FocusConfig = {
  focusMinutes: 25,
  shortMinutes: 5,
  longMinutes: 15,
  autoLogTracker: true,
};

const RING_RADIUS = 116;
const RING_CIRCUMFERENCE = 2 * Math.PI * RING_RADIUS;

function loadConfig(): FocusConfig {
  try {
    const raw = localStorage.getItem(CONFIG_KEY);
    if (!raw) return DEFAULT_CONFIG;
    const parsed = JSON.parse(raw) as Partial<FocusConfig>;
    return {
      focusMinutes: clampMins(parsed.focusMinutes, 25),
      shortMinutes: clampMins(parsed.shortMinutes, 5),
      longMinutes: clampMins(parsed.longMinutes, 15),
      autoLogTracker: parsed.autoLogTracker !== false,
    };
  } catch {
    return DEFAULT_CONFIG;
  }
}

function clampMins(val: unknown, fallback: number): number {
  const n = Number(val);
  if (!Number.isFinite(n) || n < 1 || n > 180) return fallback;
  return Math.round(n);
}

function loadTodayCount(): number {
  try {
    const raw = localStorage.getItem(COUNT_KEY);
    if (!raw) return 0;
    const parsed = JSON.parse(raw) as { date?: string; count?: number };
    return parsed.date === todayIsoDate() && typeof parsed.count === "number" ? parsed.count : 0;
  } catch {
    return 0;
  }
}

function saveTodayCount(count: number) {
  localStorage.setItem(COUNT_KEY, JSON.stringify({ date: todayIsoDate(), count }));
}

function formatClock(totalSeconds: number): string {
  const clamped = Math.max(0, totalSeconds);
  const mm = String(Math.floor(clamped / 60)).padStart(2, "0");
  const ss = String(clamped % 60).padStart(2, "0");
  return `${mm}:${ss}`;
}

export function FocusView() {
  const qc = useQueryClient();
  const [config, setConfig] = useState<FocusConfig>(loadConfig);
  const [phase, setPhase] = useState<FocusPhase>("focus");
  const [running, setRunning] = useState(false);
  const [secondsLeft, setSecondsLeft] = useState(() => loadConfig().focusMinutes * 60);
  const [completedToday, setCompletedToday] = useState<number>(loadTodayCount);
  const [linkedTaskId, setLinkedTaskId] = useState<string>("");
  const [linkedTrackerId, setLinkedTrackerId] = useState<string>("");
  const [statusMsg, setStatusMsg] = useState<string>("");

  const durationForPhase = useCallback(
    (p: FocusPhase, cfg: FocusConfig = config) => {
      if (p === "focus") return cfg.focusMinutes * 60;
      if (p === "short") return cfg.shortMinutes * 60;
      return cfg.longMinutes * 60;
    },
    [config],
  );

  useEffect(() => {
    localStorage.setItem(CONFIG_KEY, JSON.stringify(config));
  }, [config]);

  const tasksQuery = useQuery({
    queryKey: ["tasks", "open"],
    queryFn: async () => {
      const { data, error } = await api.GET("/tasks", {
        params: { query: { status: "open" } },
      });
      if (error) throw error;
      return data;
    },
  });

  const trackersQuery = useQuery({
    queryKey: ["time-trackers"],
    queryFn: async () => {
      const { data, error } = await api.GET("/time-trackers");
      if (error) throw error;
      return data;
    },
  });

  const logSession = useMutation({
    mutationFn: async (args: { trackerId: string; minutes: number; note: string }) => {
      const today = todayIsoDate();
      const { data: existing } = await api.GET("/time-trackers/{tracker_id}/entries", {
        params: { path: { tracker_id: args.trackerId }, query: { start: today, end: today } },
      });
      const current = existing?.[0];
      const addedHours = args.minutes / 60;
      const nextHours = Math.round(((current?.hours ?? 0) + addedHours) * 100) / 100;
      const nextNote = current?.note
        ? args.note && !current.note.includes(args.note)
          ? `${current.note}; ${args.note}`
          : current.note
        : args.note;
      const { error } = await api.PUT("/time-trackers/{tracker_id}/entries/{entry_date}", {
        params: { path: { tracker_id: args.trackerId, entry_date: today } },
        body: { hours: nextHours, note: nextNote },
      });
      if (error) throw error;
      return { addedHours: Math.round(addedHours * 100) / 100 };
    },
    onSuccess: (res) => {
      void qc.invalidateQueries({ queryKey: ["time-trackers"] });
      void qc.invalidateQueries({ queryKey: ["time-entries"] });
      setStatusMsg(`Logged +${res.addedHours} h to tracker.`);
    },
  });

  const handlePhaseComplete = useCallback(
    (skipped = false) => {
      setRunning(false);
      if (!skipped) {
        playTaskCompleteSound();
        if ("Notification" in window && Notification.permission === "granted") {
          new Notification(
            phase === "focus" ? "Focus session complete!" : "Break over — ready to focus?",
          );
        }
      }

      if (phase === "focus") {
        if (!skipped) {
          const nextCount = completedToday + 1;
          setCompletedToday(nextCount);
          saveTodayCount(nextCount);

          if (config.autoLogTracker && linkedTrackerId) {
            const taskTitle = (tasksQuery.data ?? []).find((t) => t.id === linkedTaskId)?.title;
            logSession.mutate({
              trackerId: linkedTrackerId,
              minutes: config.focusMinutes,
              note: taskTitle ? `Focus: ${taskTitle}` : "Focus session",
            });
          } else {
            setStatusMsg("Focus session complete! Take a breather.");
          }
          const nextPhase: FocusPhase = nextCount % 4 === 0 ? "long" : "short";
          setPhase(nextPhase);
          setSecondsLeft(durationForPhase(nextPhase));
          return;
        }
        setPhase("short");
        setSecondsLeft(durationForPhase("short"));
      } else {
        setPhase("focus");
        setSecondsLeft(durationForPhase("focus"));
        if (!skipped) setStatusMsg("Break complete — ready for the next focus block.");
      }
    },
    [
      phase,
      completedToday,
      config.autoLogTracker,
      config.focusMinutes,
      linkedTrackerId,
      linkedTaskId,
      tasksQuery.data,
      logSession,
      durationForPhase,
    ],
  );

  useEffect(() => {
    if (!running) return;
    const id = window.setInterval(() => {
      setSecondsLeft((prev) => {
        if (prev <= 1) {
          window.setTimeout(() => handlePhaseComplete(false), 0);
          return 0;
        }
        return prev - 1;
      });
    }, 1000);
    return () => window.clearInterval(id);
  }, [running, handlePhaseComplete]);

  function switchPhase(next: FocusPhase) {
    setRunning(false);
    setPhase(next);
    setSecondsLeft(durationForPhase(next));
    setStatusMsg("");
  }

  function updateMinutes(key: "focusMinutes" | "shortMinutes" | "longMinutes", raw: string) {
    const mins = clampMins(raw, config[key]);
    const nextCfg = { ...config, [key]: mins };
    setConfig(nextCfg);
    if (!running) {
      setSecondsLeft(durationForPhase(phase, nextCfg));
    }
  }

  const total = Math.max(1, durationForPhase(phase));
  const progress = 1 - secondsLeft / total;
  const dashOffset = RING_CIRCUMFERENCE * (1 - progress);
  const tasks = tasksQuery.data ?? [];
  const trackers = trackersQuery.data ?? [];
  const phaseTitle = phase === "focus" ? "Focus" : phase === "short" ? "Short Break" : "Long Break";
  const ringColor = phase === "focus" ? "#2d5a4c" : phase === "short" ? "#2b5c8a" : "#9a6b16";

  return (
    <div>
      <header style={{ marginBottom: "20px" }}>
        <h1 className={ui.title}>Focus Timer</h1>
        <p className={ui.subtitle}>
          Pomodoro timer with optional Task linking &amp; automatic Time Tracker logging.
        </p>
      </header>

      <div className={s.layout}>
        <div className={s.segmented} role="tablist" aria-label="Timer phase">
          {(
            [
              ["focus", "Focus"],
              ["short", "Short Break"],
              ["long", "Long Break"],
            ] as const
          ).map(([id, label]) => (
            <button
              key={id}
              type="button"
              role="tab"
              aria-selected={phase === id}
              className={s.segBtn}
              data-active={phase === id}
              onClick={() => switchPhase(id)}
            >
              {label}
            </button>
          ))}
        </div>

        <div className={s.ringWrap}>
          <svg className={s.ringSvg} viewBox="0 0 260 260" aria-hidden="true">
            <circle
              cx="130"
              cy="130"
              r={RING_RADIUS}
              fill="none"
              stroke="currentColor"
              strokeOpacity={0.12}
              strokeWidth="12"
            />
            <circle
              cx="130"
              cy="130"
              r={RING_RADIUS}
              fill="none"
              stroke={ringColor}
              strokeWidth="12"
              strokeLinecap="round"
              strokeDasharray={RING_CIRCUMFERENCE}
              strokeDashoffset={dashOffset}
              style={{ transition: running ? "stroke-dashoffset 0.9s linear" : "none" }}
            />
          </svg>
          <div className={s.ringCenter}>
            <span className={s.timeText}>{formatClock(secondsLeft)}</span>
            <span className={s.phaseLabel}>{phaseTitle}</span>
            <span className={s.sessionCount}>
              {completedToday} session{completedToday === 1 ? "" : "s"} today
            </span>
          </div>
        </div>

        <div className={s.controls}>
          <button
            type="button"
            className={s.controlIconBtn}
            aria-label="Reset timer"
            title="Reset"
            onClick={() => {
              setRunning(false);
              setSecondsLeft(durationForPhase(phase));
              setStatusMsg("");
            }}
          >
            <RotateCcw size={17} />
          </button>
          <button
            type="button"
            className={s.playBtn}
            onClick={() => {
              setStatusMsg("");
              setRunning((r) => !r);
            }}
          >
            {running ? <Pause size={17} /> : <Play size={17} />}
            <span>{running ? "Pause" : "Start"}</span>
          </button>
          <button
            type="button"
            className={s.controlIconBtn}
            aria-label="Skip to next phase"
            title="Skip"
            onClick={() => handlePhaseComplete(true)}
          >
            <SkipForward size={17} />
          </button>
        </div>

        {statusMsg && <div className={s.statusLine}>{statusMsg}</div>}

        <section className={s.panel}>
          <h2 className={s.panelTitle}>Link Session</h2>
          <label className={s.fieldLabel}>
            <span>Task (optional)</span>
            <select
              className={ui.input}
              value={linkedTaskId}
              onChange={(e) => setLinkedTaskId(e.target.value)}
            >
              <option value="">No task linked</option>
              {tasks.map((t) => (
                <option key={t.id} value={t.id}>
                  {t.title}
                </option>
              ))}
            </select>
          </label>
          <label className={s.fieldLabel}>
            <span>Log to Time Tracker (optional)</span>
            <select
              className={ui.input}
              value={linkedTrackerId}
              onChange={(e) => setLinkedTrackerId(e.target.value)}
            >
              <option value="">Do not log</option>
              {trackers.map((t) => (
                <option key={t.id} value={t.id}>
                  {t.name}
                </option>
              ))}
            </select>
          </label>
          {linkedTrackerId && (
            <label
              style={{ display: "inline-flex", alignItems: "center", gap: "8px", fontSize: "13px" }}
            >
              <input
                type="checkbox"
                checked={config.autoLogTracker}
                onChange={(e) =>
                  setConfig((prev) => ({ ...prev, autoLogTracker: e.target.checked }))
                }
              />
              Auto-log completed focus sessions to this tracker
            </label>
          )}
        </section>

        <section className={s.panel}>
          <h2 className={s.panelTitle}>Durations (minutes)</h2>
          <div className={s.fieldRow}>
            <label className={s.fieldLabel}>
              <span>Focus</span>
              <input
                type="number"
                min={1}
                max={180}
                className={ui.input}
                value={config.focusMinutes}
                onChange={(e) => updateMinutes("focusMinutes", e.target.value)}
              />
            </label>
            <label className={s.fieldLabel}>
              <span>Short</span>
              <input
                type="number"
                min={1}
                max={180}
                className={ui.input}
                value={config.shortMinutes}
                onChange={(e) => updateMinutes("shortMinutes", e.target.value)}
              />
            </label>
            <label className={s.fieldLabel}>
              <span>Long</span>
              <input
                type="number"
                min={1}
                max={180}
                className={ui.input}
                value={config.longMinutes}
                onChange={(e) => updateMinutes("longMinutes", e.target.value)}
              />
            </label>
          </div>
        </section>
      </div>
    </div>
  );
}
