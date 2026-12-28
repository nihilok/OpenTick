import datetime as dt
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.adapters.base import BoardAuthError
from app.adapters.google_calendar import GoogleCalendarAdapter
from app.db import get_db
from app.deps import RequestContext, get_ctx
from app.models import IntegrationConnection
from app.schemas import CalendarEventResponse

router = APIRouter(prefix="/calendar", tags=["calendar"])


@router.get("/events", response_model=list[CalendarEventResponse])
def list_calendar_events(
    ctx: Annotated[RequestContext, Depends(get_ctx)],
    db: Annotated[Session, Depends(get_db)],
    after: Annotated[dt.date | None, Query()] = None,
    before: Annotated[dt.date | None, Query()] = None,
) -> list[CalendarEventResponse]:
    conn = db.execute(
        select(IntegrationConnection).where(
            IntegrationConnection.household_id == ctx.household_id,
            IntegrationConnection.provider == "google_calendar",
            IntegrationConnection.enabled.is_(True),
        )
    ).scalar_one_or_none()
    if conn is None or conn.auth_state != "ok":
        return []

    today = dt.datetime.now(dt.UTC).date()
    start_date = after if after is not None else today
    end_date = before if before is not None else (start_date + dt.timedelta(days=14))

    adapter = GoogleCalendarAdapter(
        secret_ref=conn.secret_ref,
        config_json=conn.config_json,
    )
    try:
        raw_events = adapter.list_events(
            after=start_date.isoformat(),
            before=end_date.isoformat(),
        )
    except BoardAuthError as exc:
        conn.auth_state = "needs_reauth"
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Google Calendar authentication needs refresh",
        ) from exc

    return [CalendarEventResponse(**event) for event in raw_events]
