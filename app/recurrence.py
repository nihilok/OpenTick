import datetime as dt
from typing import Any


def next_repeat_date(
    current_due: dt.date | None,
    rule: dict[str, Any],
    *,
    today: dt.date | None = None,
) -> dt.date:
    """Compute the next scheduled due_date after completing a repeating task.

    Always returns a date strictly after ``max(current_due, today)`` (or after
    ``today`` if ``current_due`` is None) so completing an overdue task moves
    it forward instead of staying in the past.
    """
    ref_today = today if today is not None else dt.date.today()
    base = max(current_due, ref_today) if current_due is not None else ref_today
    freq = rule.get("freq")

    if freq == "weekly":
        return base + dt.timedelta(days=7)

    if freq == "weekdays":
        raw_days = rule.get("days") or []
        valid_days = {int(d) for d in raw_days if isinstance(d, int) and 0 <= d <= 6}
        if valid_days:
            for offset in range(1, 8):
                candidate = base + dt.timedelta(days=offset)
                if candidate.weekday() in valid_days:
                    return candidate

    return base + dt.timedelta(days=1)
