import datetime as dt
import decimal
from dataclasses import dataclass

from app.models import HabitLog


@dataclass(frozen=True, slots=True)
class HabitStats:
    current_streak: int
    longest_streak: int
    total_done: int
    total_skipped: int
    total_missed: int
    completion_rate: float
    heatmap: list[tuple[dt.date, str, decimal.Decimal]]


def compute_habit_stats(
    logs: list[HabitLog],
    *,
    as_of: dt.date | None = None,
) -> HabitStats:
    """Compute streaks, totals, completion rate, and sorted heatmap entries.

    ``skipped`` days do not break a streak and do not increment it; ``missed``
    days or missing days between logs break the streak.
    """
    if not logs:
        return HabitStats(
            current_streak=0,
            longest_streak=0,
            total_done=0,
            total_skipped=0,
            total_missed=0,
            completion_rate=0.0,
            heatmap=[],
        )

    by_date = {log.log_date: log for log in logs}
    sorted_dates = sorted(by_date)

    total_done = sum(1 for log in logs if log.status == "done")
    total_skipped = sum(1 for log in logs if log.status == "skipped")
    total_missed = sum(1 for log in logs if log.status == "missed")
    denom = total_done + total_missed
    completion_rate = round(total_done / denom, 4) if denom > 0 else 0.0

    longest = 0
    running = 0
    day = sorted_dates[0]
    last_day = sorted_dates[-1]
    while day <= last_day:
        entry = by_date.get(day)
        if entry is None or entry.status == "missed":
            running = 0
        elif entry.status == "done":
            running += 1
            if running > longest:
                longest = running
        # "skipped" leaves running unchanged
        day += dt.timedelta(days=1)

    end_day = as_of if as_of is not None else last_day
    current = 0
    cursor = end_day
    first_day = sorted_dates[0]
    # Allow today to be unlogged without breaking yesterday's streak
    if cursor not in by_date and cursor == as_of:
        cursor -= dt.timedelta(days=1)
    while cursor >= first_day:
        entry = by_date.get(cursor)
        if entry is None or entry.status == "missed":
            break
        if entry.status == "done":
            current += 1
        cursor -= dt.timedelta(days=1)

    heatmap = [(d, by_date[d].status, by_date[d].value) for d in sorted_dates]
    return HabitStats(
        current_streak=current,
        longest_streak=longest,
        total_done=total_done,
        total_skipped=total_skipped,
        total_missed=total_missed,
        completion_rate=completion_rate,
        heatmap=heatmap,
    )
