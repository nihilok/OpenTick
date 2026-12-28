import { useQuery } from "@tanstack/react-query";
import { CalendarDays, MapPin, RefreshCw } from "lucide-react";
import { api, todayIsoDate } from "../api/client";
import * as ui from "../components/ui.css";
import * as s from "./CalendarView.css";

function addDays(iso: string, days: number): string {
  const [y, m, d] = iso.split("-").map(Number);
  const dt = new Date(Date.UTC(y, m - 1, d + days));
  return dt.toISOString().slice(0, 10);
}

function formatDayHeading(iso: string): string {
  const [y, m, d] = iso.split("-").map(Number);
  const dt = new Date(Date.UTC(y, m - 1, d));
  return dt.toLocaleDateString(undefined, {
    weekday: "short",
    day: "numeric",
    month: "short",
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
  const endDate = addDays(today, 14);

  const eventsQuery = useQuery({
    queryKey: ["calendar-events", today, endDate],
    queryFn: async () => {
      const { data, error } = await api.GET("/calendar/events", {
        params: { query: { after: today, before: endDate } },
      });
      if (error) throw error;
      return data;
    },
  });

  const events = eventsQuery.data ?? [];
  const byDay = new Map<string, typeof events>();
  for (const ev of events) {
    const dayKey = ev.start.slice(0, 10);
    const list = byDay.get(dayKey) ?? [];
    list.push(ev);
    byDay.set(dayKey, list);
  }
  const days = [...byDay.keys()].sort();

  return (
    <div>
      <header className={ui.pageHeader}>
        <div>
          <h1 className={ui.title}>Calendar</h1>
          <p className={ui.subtitle}>
            Next 14 days from Google Calendar (read-only view).
          </p>
        </div>
        <button
          type="button"
          className={ui.ghostBtn}
          onClick={() => void eventsQuery.refetch()}
          disabled={eventsQuery.isFetching}
        >
          <RefreshCw size={13} />
          Refresh
        </button>
      </header>

      {eventsQuery.isLoading ? (
        <div className={`${ui.card} ${ui.emptyState}`}>Loading events…</div>
      ) : eventsQuery.isError ? (
        <div className={`${ui.card} ${ui.emptyState}`}>
          Could not load Google Calendar events. Check Integrations status.
        </div>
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
