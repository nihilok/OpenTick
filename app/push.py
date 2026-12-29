import base64
import datetime as dt
import hashlib
import hmac
import json
import logging
import time
import uuid
from collections.abc import Callable
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import Household, PushSubscription, Task

logger = logging.getLogger("opentick.push")

PushSender = Callable[[dict[str, Any], str], None]

ACTION_TTL_SECONDS = 48 * 3600


def _action_secret() -> bytes:
    settings = get_settings()
    key = settings.vapid_private_key or "opentick-dev-push-action-secret"
    return hashlib.sha256(f"push-action:{key}".encode()).digest()


def sign_push_action_token(
    action: str,
    task_id: uuid.UUID,
    *,
    ttl_seconds: int = ACTION_TTL_SECONDS,
) -> str:
    exp = int(time.time()) + ttl_seconds
    body = f"{action}:{task_id}:{exp}".encode()
    sig = hmac.new(_action_secret(), body, hashlib.sha256).hexdigest()
    raw = f"{action}:{task_id}:{exp}:{sig}".encode()
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def verify_push_action_token(token: str) -> tuple[str, uuid.UUID] | None:
    try:
        padded = token + "=" * ((4 - len(token) % 4) % 4)
        decoded = base64.urlsafe_b64decode(padded.encode("ascii")).decode("ascii")
        action, task_id_str, exp_str, sig = decoded.split(":", 3)
        if action not in ("done", "snooze"):
            return None
        exp = int(exp_str)
        if exp < int(time.time()):
            return None
        body = f"{action}:{task_id_str}:{exp_str}".encode()
        expected = hmac.new(_action_secret(), body, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, expected):
            return None
        return action, uuid.UUID(task_id_str)
    except Exception:
        return None


def _default_sender(subscription_info: dict[str, Any], payload: str) -> None:
    settings = get_settings()
    if not settings.vapid_private_key or not settings.vapid_public_key:
        raise RuntimeError("VAPID keys are not configured")
    from pywebpush import webpush  # type: ignore[import-untyped]

    webpush(
        subscription_info=subscription_info,
        data=payload,
        vapid_private_key=settings.vapid_private_key,
        vapid_claims={"sub": settings.vapid_subject},
    )


def _is_expired_error(exc: Exception) -> bool:
    resp = getattr(exc, "response", None)
    status_code = getattr(resp, "status_code", None)
    return status_code in (404, 410)


def dispatch_due_notifications(
    db: Session,
    *,
    sender: PushSender | None = None,
    now: dt.datetime | None = None,
    grace_hours: int = 24,
) -> int:
    """Send Web Push notifications for due open tasks and mark notified_at."""
    settings = get_settings()
    if sender is None and (not settings.vapid_private_key or not settings.vapid_public_key):
        return 0

    send_fn = sender if sender is not None else _default_sender
    current_utc = now if now is not None else dt.datetime.now(dt.UTC)
    if current_utc.tzinfo is None:
        current_utc = current_utc.replace(tzinfo=dt.UTC)

    tasks = list(
        db.execute(
            select(Task).where(
                Task.status == "open",
                Task.due_date.is_not(None),
                Task.due_time.is_not(None),
                Task.notified_at.is_(None),
            )
        )
        .scalars()
        .all()
    )
    if not tasks:
        return 0

    household_ids = {t.household_id for t in tasks}
    households = {
        h.id: h
        for h in db.execute(select(Household).where(Household.id.in_(household_ids)))
        .scalars()
        .all()
    }

    sent_count = 0
    for task in tasks:
        if task.due_date is None or task.due_time is None:
            continue
        hh = households.get(task.household_id)
        tz_name = hh.timezone if hh is not None else "UTC"
        try:
            tz = ZoneInfo(tz_name)
        except Exception:
            tz = ZoneInfo("UTC")

        due_local = dt.datetime.combine(task.due_date, task.due_time, tzinfo=tz)
        due_utc = due_local.astimezone(dt.UTC)

        if due_utc > current_utc:
            continue
        if (current_utc - due_utc) > dt.timedelta(hours=grace_hours):
            # Too old to ping; mark notified so we don't spam stale backlog tasks.
            task.notified_at = current_utc
            continue

        subs_stmt = select(PushSubscription).where(
            PushSubscription.household_id == task.household_id
        )
        if task.visibility == "private":
            subs_stmt = subs_stmt.where(PushSubscription.user_id == task.owner_id)
        elif task.assignee_id is not None:
            subs_stmt = subs_stmt.where(PushSubscription.user_id == task.assignee_id)

        subs = list(db.execute(subs_stmt).scalars().all())
        payload = json.dumps(
            {
                "title": task.title,
                "body": f"Due at {task.due_time.strftime('%H:%M')}",
                "task_id": str(task.id),
                "url": "/",
                "done_token": sign_push_action_token("done", task.id),
                "snooze_token": sign_push_action_token("snooze", task.id),
            }
        )

        delivered_any = False
        for sub in subs:
            sub_info = {
                "endpoint": sub.endpoint,
                "keys": {"p256dh": sub.p256dh, "auth": sub.auth},
            }
            try:
                send_fn(sub_info, payload)
                delivered_any = True
                sent_count += 1
            except Exception as exc:
                if _is_expired_error(exc):
                    logger.info("Removing expired push subscription %s", sub.id)
                    db.delete(sub)
                else:
                    logger.warning("Failed to send push to %s: %s", sub.id, exc)

        # Mark notified if delivered or if no subscriptions exist for this target yet.
        if delivered_any or not subs:
            task.notified_at = current_utc

    db.commit()
    return sent_count
