import { useQuery } from "@tanstack/react-query";
import { CalendarDays, ChevronLeft, ChevronRight, MapPin, RefreshCw } from "lucide-react";
import { useMemo, useState } from "react";
import { api, todayIsoDate } from "../api/client";
import * as ui from "../components/ui.css";
import * as s from "./CalendarView.css";

type CalendarMode = "month" | "week" | "agenda";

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

function getMonthGrid(anchorIso: string): { cells: { iso: string; day: number; outside: boolean }[]; after: string; before: string } {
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

export function CalendarView() {
  const today = todayIsoDate();
  const [mode, setMode] = useState<CalendarMode>("month");
  const [anchor, setAnchor] = useState(today);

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

  const events = eventsQuery.data ?? [];
  const byDay = useMemo(() => {
    const map = new Map<string, typeof events>();
    for (const ev of events) {
      const dayKey = ev.start.slice(0, 10);
      const list = map.get(dayKey) ?? [];
      list.push(ev);
      map.set(dayKey, list);
    }
    return map;
  }, [events]);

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

  return (
    <div>
      <header className={s.toolbar}>
        <div className={s.titleGroup}>
          <h1 className={ui.title}>{formatMonthTitle(anchor)}</h1>
          <p className={ui.subtitle}>Google Calendar (read-only)</p>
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
            <button
              type="button"
              className={s.navBtn}
              onClick={() => setAnchor(today)}
            >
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

          <button
            type="button"
            className={s.iconBtn}
            aria-label="Refresh events"
            title="Refresh"
            onClick={() => void eventsQuery.refetch()}
            disabled={eventsQuery.isFetching}
          >
            <RefreshCw size={14} />
          </button>
        </div>
      </header>

      {eventsQuery.isError ? (
        <div className={`${ui.card} ${ui.emptyState}`}>
          Could not load Google Calendar events. Check Integrations status.
        </div>
      ) : mode === "month" ? (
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
              const dayEvents = byDay.get(cell.iso) ?? [];
              const visible = dayEvents.slice(0, 3);
              const overflow = dayEvents.length - visible.length;
              return (
                <div key={cell.iso} className={s.dayCell} data-outside={cell.outside}>
                  <span className={s.dayNum} data-today={cell.iso === today}>
                    {cell.day}
                  </span>
                  {visible.map((ev) => (
                    <a
                      key={ev.id}
                      className={s.eventPill}
                      href={ev.html_link || undefined}
                      target={ev.html_link ? "_blank" : undefined}
                      rel={ev.html_link ? "noreferrer" : undefined}
                      title={ev.summary}
                    >
                      {ev.summary}
                    </a>
                  ))}
                  {overflow > 0 && <span className={s.moreLabel}>+{overflow} more</span>}
                </div>
              );
            })}
          </div>
        </div>
      ) : mode === "week" ? (
        <div className={s.weekGrid}>
          {range.cells.map((cell, idx) => {
            const dayEvents = byDay.get(cell.iso) ?? [];
            return (
              <div key={cell.iso} className={s.weekCol}>
                <div className={s.weekColHead}>
                  <span>{WEEKDAYS[idx]}</span>
                  <span className={s.dayNum} data-today={cell.iso === today}>
                    {cell.day}
                  </span>
                </div>
                {dayEvents.map((ev) => (
                  <a
                    key={ev.id}
                    className={s.eventPill}
                    href={ev.html_link || undefined}
                    target={ev.html_link ? "_blank" : undefined}
                    rel={ev.html_link ? "noreferrer" : undefined}
                    title={`${formatTimeRange(ev.start, ev.end, ev.all_day)} · ${ev.summary}`}
                  >
                    {ev.summary}
                  </a>
                ))}
              </div>
            );
          })}
        </div>
      ) : eventsQuery.isLoading ? (
        <div className={`${ui.card} ${ui.emptyState}`}>Loading events…</div>
      ) : days.length === 0 ? (
        <div className={`${ui.card} ${ui.emptyState}`}>
          <CalendarDays size={18} style={{ verticalAlign: "-4px", marginRight: "6px" }} />
          No upcoming events in the next 14 days.
        </div>
      ) : (
        days.map((day) => (
          <section key={day} className={s.dayGroup}>
            <h2 className={s.dayHeading}>{formatDayHeading(day)}</h2>
            <div className={s.cardList}>
              {(byDay.get(day) ?? []).map((ev) => (
                <div key={ev.id} className={s.eventRow}>
                  <span className={s.timeBadge}>
                    {formatTimeRange(ev.start, ev.end, ev.all_day)}
                  </span>
                  <div className={s.eventBody}>
                    <span className={s.eventTitle}>{ev.summary}</span>
                    {ev.location && (
                      <div className={s.eventMeta}>
                        <MapPin size={11} />
                        <span>{ev.location}</span>
                      </div>
                    )}
                  </div>
                  {ev.html_link && (
                    <a
                      className={s.link}
                      href={ev.html_link}
                      target="_blank"
                      rel="noreferrer"
                    >
                      Open
                    </a>
                  )}
                </div>
              ))}
            </div>
          </section>
        ))
      )}
    </div>
  );
}
