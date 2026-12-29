from typing import Annotated

from fastapi import APIRouter, Depends, Header, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.deps import RequestContext, get_ctx
from app.models import PushSubscription
from app.schemas import PushConfigResponse, PushSubscriptionCreate, PushSubscriptionResponse

router = APIRouter(prefix="/push", tags=["push"])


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
