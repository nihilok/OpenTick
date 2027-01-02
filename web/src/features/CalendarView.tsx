import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  CalendarDays,
  Check,
  ChevronLeft,
  ChevronRight,
  MapPin,
  RefreshCw,
  Repeat,
  SlidersHorizontal,
} from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { api, type TaskResponse, todayIsoDate } from "../api/client";
import type { components } from "../api/schema";
import { formatRepeatRule } from "../components/RepeatPicker";
import { TaskEditorModal } from "../components/TaskEditorModal";
import * as ui from "../components/ui.css";
import * as s from "./CalendarView.css";

type CalendarMode = "month" | "week" | "agenda";
type CalendarEvent = components["schemas"]["CalendarEventResponse"];

type CalendarEntry =
  | { kind: "event"; sortKey: string; key: string; event: CalendarEvent }
  | { kind: "task"; sortKey: string; key: string; task: TaskResponse };

const WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];

function parseIso(iso: string): Date {
  const [y, m, d] = iso.split("-").map(Number);
  return new Date(Date.UTC(y, m - 1, d));
}

function toIso(dt: Date): string {
  return dt.toISOString().slice(0, 10);
}

function addDays(iso: string, days: number): string {
  const dt = parseIso(iso);
  dt.setUTCDate(dt.getUTCDate() + days);
  return toIso(dt);
}

function startOfWeekMonday(iso: string): string {
  const dt = parseIso(iso);
  const dow = dt.getUTCDay();
  const offset = dow === 0 ? -6 : 1 - dow;
  dt.setUTCDate(dt.getUTCDate() + offset);
  return toIso(dt);
}

function getMonthGrid(anchorIso: string): {
  cells: { iso: string; day: number; outside: boolean }[];
  after: string;
  before: string;
} {
  const dt = parseIso(anchorIso);
  const year = dt.getUTCFullYear();
  const month = dt.getUTCMonth();
  const firstOfMonth = toIso(new Date(Date.UTC(year, month, 1)));
  const gridStart = startOfWeekMonday(firstOfMonth);
  const cells = [];
  for (let i = 0; i < 42; i++) {
    const iso = addDays(gridStart, i);
    const cellDt = parseIso(iso);
    cells.push({
      iso,
      day: cellDt.getUTCDate(),
      outside: cellDt.getUTCMonth() !== month,
    });
  }
  return { cells, after: cells[0].iso, before: addDays(cells[41].iso, 1) };
}

function formatDayHeading(iso: string): string {
  return parseIso(iso).toLocaleDateString(undefined, {
    weekday: "short",
    day: "numeric",
    month: "short",
    timeZone: "UTC",
  });
}

function formatMonthTitle(iso: string): string {
  return parseIso(iso).toLocaleDateString(undefined, {
    month: "long",
    year: "numeric",
    timeZone: "UTC",
  });
}

function formatTimeRange(start: string, end: string, allDay: boolean): string {
  if (allDay) return "All day";
  const fmt = (val: string) =>
    new Date(val).toLocaleTimeString(undefined, {
      hour: "2-digit",
      minute: "2-digit",
    });
  return end ? `${fmt(start)} – ${fmt(end)}` : fmt(start);
}

function eventSortKey(ev: CalendarEvent): string {
  if (ev.all_day) return "0:";
  const dt = new Date(ev.start);
  const hh = String(dt.getHours()).padStart(2, "0");
  const mm = String(dt.getMinutes()).padStart(2, "0");
  return `1:${hh}:${mm}`;
}

function taskSortKey(task: TaskResponse): string {
  if (!task.due_time) return "0:t";
  return `1:${task.due_time.slice(0, 5)}`;
}

function formatTaskTime(task: TaskResponse): string {
  return task.due_time ? task.due_time.slice(0, 5) : "Task";
}

export function CalendarView() {
  const qc = useQueryClient();
  const today = todayIsoDate();
  const [mode, setMode] = useState<CalendarMode>("month");
  const [anchor, setAnchor] = useState(today);
  const [editingTask, setEditingTask] = useState<TaskResponse | null>(null);
  const [pickerOpen, setPickerOpen] = useState(false);
  const pickerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!pickerOpen) return;
    function onDocClick(e: MouseEvent) {
      if (pickerRef.current && !pickerRef.current.contains(e.target as Node)) {
        setPickerOpen(false);
      }
    }
    function onKey(e: KeyboardEvent) {
      if (e.key === "Escape") setPickerOpen(false);
    }
    document.addEventListener("mousedown", onDocClick);
    window.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onDocClick);
      window.removeEventListener("keydown", onKey);
    };
  }, [pickerOpen]);

  const range = useMemo(() => {
    if (mode === "month") {
      return getMonthGrid(anchor);
    }
    if (mode === "week") {
      const start = startOfWeekMonday(anchor);
      const cells = Array.from({ length: 7 }, (_, i) => {
        const iso = addDays(start, i);
        return { iso, day: parseIso(iso).getUTCDate(), outside: false };
      });
      return { cells, after: start, before: addDays(start, 7) };
    }
    return { cells: [], after: anchor, before: addDays(anchor, 14) };
  }, [mode, anchor]);

  const calendarsQuery = useQuery({
    queryKey: ["calendar-calendars"],
    enabled: pickerOpen,
    retry: false,
    queryFn: async () => {
      const { data, error } = await api.GET("/calendar/calendars");
      if (error) throw error;
      return data;
    },
  });

  const saveCalendars = useMutation({
    mutationFn: async (calendarIds: string[]) => {
      const { data, error } = await api.PUT("/calendar/calendars", {
        body: { calendar_ids: calendarIds },
      });
      if (error) throw error;
      return data;
    },
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["calendar-calendars"] });
      void qc.invalidateQueries({ queryKey: ["calendar-events"] });
    },
  });

  function toggleCalendar(calId: string) {
    const list = calendarsQuery.data ?? [];
    const nextIds = list
      .filter((c) => (c.id === calId ? !c.selected : c.selected))
      .map((c) => c.id);
    saveCalendars.mutate(nextIds);
  }

  const eventsQuery = useQuery({
    queryKey: ["calendar-events", range.after, range.before],
    queryFn: async () => {
      const { data, error } = await api.GET("/calendar/events", {
        params: { query: { after: range.after, before: range.before } },
      });
      if (error) throw error;
      return data;
    },
  });

  const tasksQuery = useQuery({
    queryKey: ["tasks", "open"],
    refetchInterval: 30_000,
    refetchIntervalInBackground: false,
    queryFn: async () => {
      const { data, error } = await api.GET("/tasks", {
        params: { query: { status: "open" } },
      });
      if (error) throw error;
      return data;
    },
  });

  const completeTask = useMutation({
    mutationFn: async (taskId: string) => {
      const { error } = await api.PATCH("/tasks/{task_id}", {
        params: { path: { task_id: taskId } },
        body: { status: "done" },
      });
      if (error) throw error;
    },
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["tasks"] });
      void qc.invalidateQueries({ queryKey: ["matrix"] });
    },
  });

  const events = eventsQuery.data ?? [];
  const tasks = tasksQuery.data ?? [];

  const byDay = useMemo(() => {
    const map = new Map<string, CalendarEntry[]>();
    const push = (dayKey: string, entry: CalendarEntry) => {
      const list = map.get(dayKey) ?? [];
      list.push(entry);
      map.set(dayKey, list);
    };

    for (const ev of events) {
      const dayKey = ev.start.slice(0, 10);
      push(dayKey, {
        kind: "event",
        sortKey: `${eventSortKey(ev)}:${ev.summary}`,
        key: `ev:${ev.id}:${ev.start}`,
        event: ev,
      });
    }

    for (const task of tasks) {
      if (!task.due_date) continue;
      if (task.due_date < range.after || task.due_date >= range.before) continue;
      push(task.due_date, {
        kind: "task",
        sortKey: `${taskSortKey(task)}:${task.title}`,
        key: `task:${task.id}`,
        task,
      });
    }

    for (const list of map.values()) {
      list.sort((a, b) => a.sortKey.localeCompare(b.sortKey));
    }
    return map;
  }, [events, tasks, range.after, range.before]);

  function stepRange(dir: -1 | 1) {
    if (mode === "month") {
      const dt = parseIso(anchor);
      dt.setUTCDate(1);
      dt.setUTCMonth(dt.getUTCMonth() + dir);
      setAnchor(toIso(dt));
    } else if (mode === "week") {
      setAnchor(addDays(anchor, dir * 7));
    } else {
      setAnchor(addDays(anchor, dir * 14));
    }
  }

  const days = [...byDay.keys()].sort();
  const isFetching = eventsQuery.isFetching || tasksQuery.isFetching;
  const isInitialLoading = eventsQuery.isLoading && tasksQuery.isLoading;

  return (
    <div>
      <header className={s.toolbar}>
        <div className={s.titleGroup}>
          <h1 className={ui.title}>{formatMonthTitle(anchor)}</h1>
          <p className={ui.subtitle}>Events &amp; scheduled tasks</p>
        </div>

        <div className={s.controls}>
          <div className={s.segmented} role="tablist" aria-label="Calendar view">
            {(["month", "week", "agenda"] as const).map((m) => (
              <button
                key={m}
                type="button"
                role="tab"
                aria-selected={mode === m}
                className={s.segBtn}
                data-active={mode === m}
                onClick={() => setMode(m)}
              >
                {m[0].toUpperCase() + m.slice(1)}
              </button>
            ))}
          </div>

          <div className={s.navGroup}>
            <button
              type="button"
              className={s.navBtn}
              aria-label="Previous"
              onClick={() => stepRange(-1)}
            >
              <ChevronLeft size={15} />
            </button>
            <div className={s.navDivider} />
            <button type="button" className={s.navBtn} onClick={() => setAnchor(today)}>
              Today
            </button>
            <div className={s.navDivider} />
            <button
              type="button"
              className={s.navBtn}
              aria-label="Next"
              onClick={() => stepRange(1)}
            >
              <ChevronRight size={15} />
            </button>
          </div>

          <div className={s.pickerWrap} ref={pickerRef}>
            <button
              type="button"
              className={s.pickerBtn}
              data-open={pickerOpen}
              aria-expanded={pickerOpen}
              aria-haspopup="dialog"
              onClick={() => setPickerOpen((open) => !open)}
            >
              <SlidersHorizontal size={13} />
              <span>Calendars</span>
            </button>

            {pickerOpen && (
              <div className={s.pickerPopover} role="dialog" aria-label="Select calendars">
                <div className={s.pickerHeading}>Google Calendars</div>
                {calendarsQuery.isLoading ? (
                  <div className={s.pickerHint}>Loading calendars…</div>
                ) : calendarsQuery.isError ? (
                  <div className={s.pickerHint}>
                    Could not list Google Calendars. Re-run <code>opentick gcal-auth</code> on the
                    server to grant calendar list access.
                  </div>
                ) : (calendarsQuery.data ?? []).length === 0 ? (
                  <div className={s.pickerHint}>No Google Calendars connected.</div>
                ) : (
                  (calendarsQuery.data ?? []).map((cal) => (
                    <label key={cal.id} className={s.pickerItem}>
                      <input
                        type="checkbox"
                        checked={cal.selected}
                        disabled={saveCalendars.isPending}
                        onChange={() => toggleCalendar(cal.id)}
                      />
                      <span
                        className={s.pickerDot}
                        style={
                          cal.background_color
                            ? { backgroundColor: cal.background_color }
                            : undefined
                        }
                      />
                      <span className={s.pickerLabel}>{cal.summary}</span>
                      {cal.primary && <span className={s.pickerBadge}>Primary</span>}
                    </label>
                  ))
                )}
              </div>
            )}
          </div>

          <button
            type="button"
            className={s.iconBtn}
            aria-label="Refresh events"
            title="Refresh"
            onClick={() => {
              void eventsQuery.refetch();
              void tasksQuery.refetch();
            }}
            disabled={isFetching}
          >
            <RefreshCw size={14} />
          </button>
        </div>
      </header>

      {eventsQuery.isError && (
        <div className={s.errorBanner}>
          Could not load Google Calendar events. Showing scheduled tasks only — check Integrations
          status.
        </div>
      )}

      {mode === "month" ? (
        <div className={s.monthFrame}>
          <div className={s.weekdayHeader}>
            {WEEKDAYS.map((wd) => (
              <div key={wd} className={s.weekdayCell}>
                {wd}
              </div>
            ))}
          </div>
          <div className={s.monthGrid}>
            {range.cells.map((cell) => {
              const dayItems = byDay.get(cell.iso) ?? [];
              const visible = dayItems.slice(0, 4);
              const overflow = dayItems.length - visible.length;
              return (
                <div key={cell.iso} className={s.dayCell} data-outside={cell.outside}>
                  <span className={s.dayNum} data-today={cell.iso === today}>
                    {cell.day}
                  </span>
                  {visible.map((item) =>
                    item.kind === "event" ? (
                      <a
                        key={item.key}
                        className={s.eventPill}
                        href={item.event.html_link || undefined}
                        target={item.event.html_link ? "_blank" : undefined}
                        rel={item.event.html_link ? "noreferrer" : undefined}
                        title={
                          item.event.calendar_name
                            ? `${item.event.calendar_name} · ${item.event.summary}`
                            : item.event.summary
                        }
                      >
                        {item.event.calendar_color && (
                          <span
                            className={s.calDot}
                            style={{ backgroundColor: item.event.calendar_color }}
                          />
                        )}
                        {item.event.summary}
                      </a>
                    ) : (
                      <button
                        key={item.key}
                        type="button"
                        className={s.taskPill}
                        onClick={() => setEditingTask(item.task)}
                        title={
                          item.task.due_time
                            ? `${item.task.due_time.slice(0, 5)} · ${item.task.title}`
                            : item.task.title
                        }
                      >
                        <span
                          className={s.taskPillCheck}
                          data-q={item.task.eisenhower_quadrant}
                          onClick={(e) => {
                            e.stopPropagation();
                            completeTask.mutate(item.task.id);
                          }}
                          role="button"
                          tabIndex={0}
                          aria-label={`Complete ${item.task.title}`}
                          onKeyDown={(e) => {
                            if (e.key === "Enter" || e.key === " ") {
                              e.stopPropagation();
                              e.preventDefault();
                              completeTask.mutate(item.task.id);
                            }
                          }}
                        />
                        {item.task.due_time && (
                          <span className={s.taskPillTime}>{item.task.due_time.slice(0, 5)}</span>
                        )}
                        <span className={s.taskPillTitle}>{item.task.title}</span>
                      </button>
                    ),
                  )}
                  {overflow > 0 && <span className={s.moreLabel}>+{overflow} more</span>}
                </div>
              );
            })}
          </div>
        </div>
      ) : mode === "week" ? (
        <div className={s.weekGrid}>
          {range.cells.map((cell, idx) => {
            const dayItems = byDay.get(cell.iso) ?? [];
            return (
              <div key={cell.iso} className={s.weekCol}>
                <div className={s.weekColHead}>
                  <span>{WEEKDAYS[idx]}</span>
                  <span className={s.dayNum} data-today={cell.iso === today}>
                    {cell.day}
                  </span>
                </div>
                {dayItems.map((item) =>
                  item.kind === "event" ? (
                    <a
                      key={item.key}
                      className={s.eventPill}
                      href={item.event.html_link || undefined}
                      target={item.event.html_link ? "_blank" : undefined}
                      rel={item.event.html_link ? "noreferrer" : undefined}
                      title={
                        item.event.calendar_name
                          ? `${item.event.calendar_name} · ${formatTimeRange(item.event.start, item.event.end, item.event.all_day)} · ${item.event.summary}`
                          : `${formatTimeRange(item.event.start, item.event.end, item.event.all_day)} · ${item.event.summary}`
                      }
                    >
                      {item.event.calendar_color && (
                        <span
                          className={s.calDot}
                          style={{ backgroundColor: item.event.calendar_color }}
                        />
                      )}
                      {item.event.summary}
                    </a>
                  ) : (
                    <button
                      key={item.key}
                      type="button"
                      className={s.taskPill}
                      onClick={() => setEditingTask(item.task)}
                      title={
                        item.task.due_time
                          ? `${item.task.due_time.slice(0, 5)} · ${item.task.title}`
                          : item.task.title
                      }
                    >
                      <span
                        className={s.taskPillCheck}
                        data-q={item.task.eisenhower_quadrant}
                        onClick={(e) => {
                          e.stopPropagation();
                          completeTask.mutate(item.task.id);
                        }}
                        role="button"
                        tabIndex={0}
                        aria-label={`Complete ${item.task.title}`}
                        onKeyDown={(e) => {
                          if (e.key === "Enter" || e.key === " ") {
                            e.stopPropagation();
                            e.preventDefault();
                            completeTask.mutate(item.task.id);
                          }
                        }}
                      />
                      {item.task.due_time && (
                        <span className={s.taskPillTime}>{item.task.due_time.slice(0, 5)}</span>
                      )}
                      <span className={s.taskPillTitle}>{item.task.title}</span>
                    </button>
                  ),
                )}
              </div>
            );
          })}
        </div>
      ) : isInitialLoading ? (
        <div className={`${ui.card} ${ui.emptyState}`}>Loading schedule…</div>
      ) : days.length === 0 ? (
        <div className={`${ui.card} ${ui.emptyState}`}>
          <CalendarDays size={18} style={{ verticalAlign: "-4px", marginRight: "6px" }} />
          No upcoming events or scheduled tasks in the next 14 days.
        </div>
      ) : (
        days.map((day) => (
          <section key={day} className={s.dayGroup}>
            <h2 className={s.dayHeading}>{formatDayHeading(day)}</h2>
            <div className={s.cardList}>
              {(byDay.get(day) ?? []).map((item) =>
                item.kind === "event" ? (
                  <div key={item.key} className={s.eventRow}>
                    <span className={s.timeBadge}>
                      {formatTimeRange(item.event.start, item.event.end, item.event.all_day)}
                    </span>
                    <div className={s.eventBody}>
                      <span className={s.eventTitle}>{item.event.summary}</span>
                      {(item.event.location || item.event.calendar_name) && (
                        <div className={s.eventMeta}>
                          {item.event.calendar_name && (
                            <span style={{ display: "inline-flex", alignItems: "center" }}>
                              {item.event.calendar_color && (
                                <span
                                  className={s.calDot}
                                  style={{ backgroundColor: item.event.calendar_color }}
                                />
                              )}
                              {item.event.calendar_name}
                            </span>
                          )}
                          {item.event.location && (
                            <span
                              style={{ display: "inline-flex", alignItems: "center", gap: "3px" }}
                            >
                              <MapPin size={11} />
                              <span>{item.event.location}</span>
                            </span>
                          )}
                        </div>
                      )}
                    </div>
                    {item.event.html_link && (
                      <a
                        className={s.link}
                        href={item.event.html_link}
                        target="_blank"
                        rel="noreferrer"
                      >
                        Open
                      </a>
                    )}
                  </div>
                ) : (
                  <div key={item.key} className={s.eventRow}>
                    <button
                      type="button"
                      className={s.taskCheckBtn}
                      data-q={item.task.eisenhower_quadrant}
                      aria-label={`Complete ${item.task.title}`}
                      onClick={() => completeTask.mutate(item.task.id)}
                      disabled={completeTask.isPending}
                    >
                      <Check size={11} strokeWidth={3} />
                    </button>
                    <span className={s.taskTimeBadge}>{formatTaskTime(item.task)}</span>
                    <button
                      type="button"
                      className={s.taskRowBtn}
                      onClick={() => setEditingTask(item.task)}
                    >
                      <span className={s.eventTitle}>{item.task.title}</span>
                      <div className={s.eventMeta}>
                        <span className={s.priorityTag} data-q={item.task.eisenhower_quadrant}>
                          {item.task.eisenhower_quadrant}
                        </span>
                        {item.task.repeat_rule && (
                          <span
                            style={{ display: "inline-flex", alignItems: "center", gap: "3px" }}
                          >
                            <Repeat size={11} />
                            {formatRepeatRule(item.task.repeat_rule)}
                          </span>
                        )}
                      </div>
                    </button>
                  </div>
                ),
              )}
            </div>
          </section>
        ))
      )}

      {editingTask && <TaskEditorModal task={editingTask} onClose={() => setEditingTask(null)} />}
    </div>
  );
}
