export type TokenKind = "text" | "date" | "priority" | "tag";

export interface TextSegment {
  text: string;
  kind: TokenKind;
}

export interface ParsedQuickAdd {
  cleanTitle: string;
  dueDate: string | null;
  dueTime: string | null;
  dateLabel: string | null;
  priorityIdx: number | null;
  tagNames: string[];
  activeTagQuery: string | null;
  segments: TextSegment[];
}

const WEEKDAYS: Record<string, number> = {
  sun: 0,
  sunday: 0,
  mon: 1,
  monday: 1,
  tue: 2,
  tues: 2,
  tuesday: 2,
  wed: 3,
  wednesday: 3,
  thu: 4,
  thur: 4,
  thurs: 4,
  thursday: 4,
  fri: 5,
  friday: 5,
  sat: 6,
  saturday: 6,
};

function toIsoDate(d: Date): string {
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${y}-${m}-${day}`;
}

export function formatShortTime(timeStr: string): string {
  // Accept "HH:MM" or "HH:MM:SS"
  const parts = timeStr.split(":");
  if (parts.length < 2) return timeStr;
  return `${parts[0].padStart(2, "0")}:${parts[1].padStart(2, "0")}`;
}

export function formatShortDate(iso: string, today: Date = new Date()): string {
  const todayIso = toIsoDate(today);
  if (iso === todayIso) return "Today";

  const tomorrow = new Date(today.getFullYear(), today.getMonth(), today.getDate() + 1);
  if (iso === toIsoDate(tomorrow)) return "Tomorrow";

  const [y, m, d] = iso.split("-").map(Number);
  if (!y || !m || !d) return iso;
  const target = new Date(y, m - 1, d);
  const diffDays = Math.round(
    (target.getTime() -
      new Date(today.getFullYear(), today.getMonth(), today.getDate()).getTime()) /
      86_400_000,
  );
  if (diffDays > 1 && diffDays < 7) {
    return target.toLocaleDateString(undefined, { weekday: "short" });
  }
  return target.toLocaleDateString(undefined, { month: "short", day: "numeric" });
}

function resolveDateToken(raw: string, today: Date): { iso: string; label: string } | null {
  const lower = raw.toLowerCase();
  const base = new Date(today.getFullYear(), today.getMonth(), today.getDate());

  if (lower === "today" || lower === "tod") {
    return { iso: toIsoDate(base), label: "Today" };
  }
  if (lower === "tomorrow" || lower === "tmr") {
    const t = new Date(base);
    t.setDate(t.getDate() + 1);
    return { iso: toIsoDate(t), label: "Tomorrow" };
  }
  if (lower in WEEKDAYS) {
    const targetDay = WEEKDAYS[lower];
    const currentDay = base.getDay();
    let delta = (targetDay - currentDay + 7) % 7;
    if (delta === 0) delta = 7;
    const t = new Date(base);
    t.setDate(t.getDate() + delta);
    const iso = toIsoDate(t);
    return { iso, label: formatShortDate(iso, today) };
  }
  if (/^\d{4}-\d{2}-\d{2}$/.test(raw)) {
    const [y, m, d] = raw.split("-").map(Number);
    const check = new Date(y, m - 1, d);
    if (check.getFullYear() === y && check.getMonth() === m - 1 && check.getDate() === d) {
      return { iso: raw, label: formatShortDate(raw, today) };
    }
  }
  return null;
}

function resolveTimeToken(raw: string): string | null {
  const m24 = raw.match(/^([01]?\d|2[0-3]):([0-5]\d)$/);
  if (m24) {
    return `${m24[1].padStart(2, "0")}:${m24[2]}`;
  }
  const m12 = raw.toLowerCase().match(/^(1[0-2]|0?[1-9])(?::([0-5]\d))?(am|pm)$/);
  if (m12) {
    let hour = Number(m12[1]);
    const minute = m12[2] ?? "00";
    const meridiem = m12[3];
    if (meridiem === "am" && hour === 12) hour = 0;
    if (meridiem === "pm" && hour !== 12) hour += 12;
    return `${String(hour).padStart(2, "0")}:${minute}`;
  }
  return null;
}

const TOKEN_RE =
  /(^|\s)(#[\w-]+|![1-4]|\d{4}-\d{2}-\d{2}|(?:[01]?\d|2[0-3]):[0-5]\d|(?:1[0-2]|0?[1-9])(?::[0-5]\d)?(?:am|pm)|today|tod|tomorrow|tmr|monday|mon|tuesday|tues|tue|wednesday|wed|thursday|thurs|thur|thu|friday|fri|saturday|sat|sunday|sun)(?=\s|$)/gi;

export function parseQuickAdd(input: string, today: Date = new Date()): ParsedQuickAdd {
  let dueDate: string | null = null;
  let dueTime: string | null = null;
  let dateLabel: string | null = null;
  let priorityIdx: number | null = null;
  const tagNames: string[] = [];
  const seenTags = new Set<string>();
  const segments: TextSegment[] = [];
  const titleParts: string[] = [];

  let cursor = 0;
  for (const match of input.matchAll(TOKEN_RE)) {
    const fullIndex = match.index ?? 0;
    const leading = match[1] ?? "";
    const token = match[2] ?? "";
    const tokenStart = fullIndex + leading.length;
    const tokenEnd = tokenStart + token.length;

    if (tokenStart > cursor) {
      const text = input.slice(cursor, tokenStart);
      segments.push({ text, kind: "text" });
      titleParts.push(text);
    }

    let kind: TokenKind = "text";
    if (token.startsWith("#") && token.length > 1) {
      kind = "tag";
      const tag = token.slice(1);
      const key = tag.toLowerCase();
      if (!seenTags.has(key)) {
        seenTags.add(key);
        tagNames.push(tag);
      }
    } else if (/^![1-4]$/.test(token) && priorityIdx === null) {
      kind = "priority";
      priorityIdx = Number(token.slice(1)) - 1;
    } else {
      const resolvedTime: string | null = dueTime === null ? resolveTimeToken(token) : null;
      if (resolvedTime) {
        kind = "date";
        dueTime = resolvedTime;
      } else if (dueDate === null) {
        const resolved = resolveDateToken(token, today);
        if (resolved) {
          kind = "date";
          dueDate = resolved.iso;
          dateLabel = resolved.label;
        }
      }
    }

    segments.push({ text: token, kind });
    if (kind === "text") {
      titleParts.push(token);
    }
    cursor = tokenEnd;
  }

  if (cursor < input.length) {
    const tail = input.slice(cursor);
    segments.push({ text: tail, kind: "text" });
    titleParts.push(tail);
  }

  const collapsed = titleParts.join("").replace(/\s+/g, " ").trim();
  const cleanTitle = collapsed || input.trim();

  const hashMatch = input.match(/(?:^|\s)#([\w-]*)$/);
  const activeTagQuery = hashMatch ? hashMatch[1] : null;

  return {
    cleanTitle,
    dueDate,
    dueTime,
    dateLabel,
    priorityIdx,
    tagNames,
    activeTagQuery,
    segments,
  };
}
