import datetime as dt
from typing import Annotated, Literal
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Header, HTTPException, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.deps import RequestContext, get_ctx
from app.models import Household, PushSubscription, Task
from app.push import verify_push_action_token
from app.schemas import PushConfigResponse, PushSubscriptionCreate, PushSubscriptionResponse
from app.sync_outbox import apply_task_update_with_outbox

router = APIRouter(prefix="/push", tags=["push"])


class PushActionRequest(BaseModel):
    token: str = Field(min_length=1)
    snooze_minutes: int = Field(default=15, ge=1, le=240)


class PushActionResponse(BaseModel):
    status: Literal["ok"] = "ok"
    action: Literal["done", "snooze"]
    due_date: dt.date | None = None
    due_time: dt.time | None = None


@router.get("/config", response_model=PushConfigResponse)
def get_push_config(
    _ctx: Annotated[RequestContext, Depends(get_ctx)],
) -> PushConfigResponse:
    settings = get_settings()
    enabled = bool(settings.vapid_public_key and settings.vapid_private_key)
    return PushConfigResponse(
        enabled=enabled,
        vapid_public_key=settings.vapid_public_key if enabled else "",
    )


@router.post(
    "/subscriptions",
    response_model=PushSubscriptionResponse,
    status_code=status.HTTP_201_CREATED,
)
def upsert_subscription(
    payload: PushSubscriptionCreate,
    ctx: Annotated[RequestContext, Depends(get_ctx)],
    db: Annotated[Session, Depends(get_db)],
    user_agent: Annotated[str | None, Header()] = None,
) -> PushSubscriptionResponse:
    existing = db.execute(
        select(PushSubscription).where(PushSubscription.endpoint == payload.endpoint)
    ).scalar_one_or_none()
    ua = payload.user_agent or (user_agent or "")
    if existing is not None:
        existing.household_id = ctx.household_id
        existing.user_id = ctx.user_id
        existing.p256dh = payload.keys.p256dh
        existing.auth = payload.keys.auth
        existing.user_agent = ua
        db.commit()
        db.refresh(existing)
        return PushSubscriptionResponse.model_validate(existing)

    sub = PushSubscription(
        household_id=ctx.household_id,
        user_id=ctx.user_id,
        endpoint=payload.endpoint,
        p256dh=payload.keys.p256dh,
        auth=payload.keys.auth,
        user_agent=ua,
    )
    db.add(sub)
    db.commit()
    db.refresh(sub)
    return PushSubscriptionResponse.model_validate(sub)


@router.delete("/subscriptions", status_code=status.HTTP_204_NO_CONTENT)
def delete_subscription(
    endpoint: str,
    ctx: Annotated[RequestContext, Depends(get_ctx)],
    db: Annotated[Session, Depends(get_db)],
) -> Response:
    existing = db.execute(
        select(PushSubscription).where(
            PushSubscription.endpoint == endpoint,
            PushSubscription.household_id == ctx.household_id,
            PushSubscription.user_id == ctx.user_id,
        )
    ).scalar_one_or_none()
    if existing is not None:
        db.delete(existing)
        db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/action", response_model=PushActionResponse)
def execute_push_action(
    payload: PushActionRequest,
    db: Annotated[Session, Depends(get_db)],
) -> PushActionResponse:
    verified = verify_push_action_token(payload.token)
    if verified is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired notification action token",
        )
    action, task_id = verified
    task = db.execute(select(Task).where(Task.id == task_id)).scalar_one_or_none()
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")

    if action == "done":
        apply_task_update_with_outbox(db, task=task, updates={"status": "done"})
        db.commit()
        return PushActionResponse(action="done", due_date=task.due_date, due_time=task.due_time)

    hh = db.execute(select(Household).where(Household.id == task.household_id)).scalar_one_or_none()
    tz_name = hh.timezone if hh is not None else "UTC"
    try:
        tz = ZoneInfo(tz_name)
    except Exception:
        tz = ZoneInfo("UTC")

    now_local = dt.datetime.now(dt.UTC).astimezone(tz)
    target = (now_local + dt.timedelta(minutes=payload.snooze_minutes)).replace(
        second=0, microsecond=0
    )
    apply_task_update_with_outbox(
        db,
        task=task,
        updates={
            "due_date": target.date(),
            "due_time": target.time(),
            "status": "open",
        },
    )
    db.commit()
    return PushActionResponse(action="snooze", due_date=target.date(), due_time=target.time())
