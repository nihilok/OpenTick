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
from app.schemas import CalendarEventResponse, CalendarInfoResponse, CalendarSelectionUpdate

router = APIRouter(prefix="/calendar", tags=["calendar"])


def _get_gcal_connection(ctx: RequestContext, db: Session) -> IntegrationConnection | None:
    return db.execute(
        select(IntegrationConnection).where(
            IntegrationConnection.household_id == ctx.household_id,
            IntegrationConnection.provider == "google_calendar",
            IntegrationConnection.enabled.is_(True),
        )
    ).scalar_one_or_none()


def _selected_calendar_ids(conn: IntegrationConnection) -> list[str]:
    cfg = conn.config_json or {}
    if "calendar_ids" in cfg and isinstance(cfg["calendar_ids"], list):
        return [str(cid).strip() for cid in cfg["calendar_ids"] if str(cid).strip()]
    fallback = str(cfg.get("calendar_id", "primary")).strip() or "primary"
    return [fallback]


@router.get("/calendars", response_model=list[CalendarInfoResponse])
def list_calendars(
    ctx: Annotated[RequestContext, Depends(get_ctx)],
    db: Annotated[Session, Depends(get_db)],
) -> list[CalendarInfoResponse]:
    conn = _get_gcal_connection(ctx, db)
    if conn is None or conn.auth_state != "ok":
        return []

    adapter = GoogleCalendarAdapter(
        secret_ref=conn.secret_ref,
        config_json=conn.config_json,
    )
    try:
        raw_calendars = adapter.list_calendars()
    except BoardAuthError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "Could not list Google Calendars. Re-run 'opentick gcal-auth' "
                "to grant calendar list access."
            ),
        ) from exc

    cfg = conn.config_json or {}
    has_explicit = "calendar_ids" in cfg and isinstance(cfg["calendar_ids"], list)
    selected_set = set(_selected_calendar_ids(conn))
    default_id = str(cfg.get("calendar_id", "primary")).strip() or "primary"

    result: list[CalendarInfoResponse] = []
    for cal in raw_calendars:
        cal_id = str(cal["id"])
        is_primary = bool(cal.get("primary", False))
        if has_explicit:
            selected = cal_id in selected_set or (is_primary and "primary" in selected_set)
        else:
            selected = cal_id == default_id or (is_primary and default_id == "primary")
        result.append(
            CalendarInfoResponse(
                id=cal_id,
                summary=str(cal["summary"]),
                background_color=str(cal.get("background_color") or ""),
                primary=is_primary,
                selected=selected,
            )
        )
    return result


@router.put("/calendars", response_model=CalendarSelectionUpdate)
def update_selected_calendars(
    payload: CalendarSelectionUpdate,
    ctx: Annotated[RequestContext, Depends(get_ctx)],
    db: Annotated[Session, Depends(get_db)],
) -> CalendarSelectionUpdate:
    conn = _get_gcal_connection(ctx, db)
    if conn is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Google Calendar integration is not enabled",
        )
    deduped = list(dict.fromkeys(cid.strip() for cid in payload.calendar_ids if cid.strip()))
    new_cfg = dict(conn.config_json or {})
    new_cfg["calendar_ids"] = deduped
    conn.config_json = new_cfg
    db.commit()
    return CalendarSelectionUpdate(calendar_ids=deduped)


@router.get("/events", response_model=list[CalendarEventResponse])
def list_calendar_events(
    ctx: Annotated[RequestContext, Depends(get_ctx)],
    db: Annotated[Session, Depends(get_db)],
    after: Annotated[dt.date | None, Query()] = None,
    before: Annotated[dt.date | None, Query()] = None,
) -> list[CalendarEventResponse]:
    conn = _get_gcal_connection(ctx, db)
    if conn is None or conn.auth_state != "ok":
        return []

    today = dt.datetime.now(dt.UTC).date()
    start_date = after if after is not None else today
    end_date = before if before is not None else (start_date + dt.timedelta(days=14))

    adapter = GoogleCalendarAdapter(
        secret_ref=conn.secret_ref,
        config_json=conn.config_json,
    )
    selected_ids = _selected_calendar_ids(conn)
    if not selected_ids:
        return []

    meta_by_id: dict[str, tuple[str, str]] = {}
    try:
        for cal in adapter.list_calendars():
            meta_by_id[str(cal["id"])] = (
                str(cal["summary"]),
                str(cal.get("background_color") or ""),
            )
            if cal.get("primary"):
                meta_by_id["primary"] = meta_by_id[str(cal["id"])]
    except BoardAuthError:
        # Tokens minted before calendarlist.readonly was added can still read events
        pass

    merged: list[CalendarEventResponse] = []
    for cal_id in selected_ids:
        try:
            raw_events = adapter.list_events(
                after=start_date.isoformat(),
                before=end_date.isoformat(),
                calendar_id=cal_id,
            )
        except BoardAuthError as exc:
            conn.auth_state = "needs_reauth"
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Google Calendar authentication needs refresh",
            ) from exc
        cal_name, cal_color = meta_by_id.get(cal_id, ("", ""))
        for event in raw_events:
            merged.append(
                CalendarEventResponse(
                    **event,
                    calendar_name=cal_name,
                    calendar_color=cal_color,
                )
            )

    merged.sort(key=lambda e: e.start)
    return merged
