import datetime as dt
import decimal
import io
import re
import uuid
from typing import Annotated, cast

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from fastapi.responses import StreamingResponse
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import RequestContext, get_ctx, visibility_clause
from app.models import TimeEntry, TimeTracker
from app.schemas import (
    TimeEntryBulkRequest,
    TimeEntryBulkResponse,
    TimeEntryImportItem,
    TimeEntryImportResponse,
    TimeEntryResponse,
    TimeEntryUpsert,
    TimeTrackerCreate,
    TimeTrackerResponse,
    TimeTrackerUpdate,
    Visibility,
)

router = APIRouter(prefix="/time-trackers", tags=["time-trackers"])


def _get_visible_tracker_or_404(
    db: Session, ctx: RequestContext, tracker_id: uuid.UUID
) -> TimeTracker:
    tracker = db.execute(
        select(TimeTracker).where(
            TimeTracker.id == tracker_id,
            visibility_clause(TimeTracker, ctx),
        )
    ).scalar_one_or_none()
    if tracker is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Time tracker not found")
    return tracker


def _get_owned_tracker_or_error(
    db: Session, ctx: RequestContext, tracker_id: uuid.UUID
) -> TimeTracker:
    tracker = _get_visible_tracker_or_404(db, ctx, tracker_id)
    if tracker.owner_id != ctx.user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the tracker owner can modify this tracker",
        )
    return tracker


def _to_tracker_response(tracker: TimeTracker, month_total: float = 0.0) -> TimeTrackerResponse:
    return TimeTrackerResponse(
        id=tracker.id,
        household_id=tracker.household_id,
        owner_id=tracker.owner_id,
        visibility=cast(Visibility, tracker.visibility),
        name=tracker.name,
        colour=tracker.colour,
        unit=tracker.unit,
        month_total=round(month_total, 2),
        created_at=tracker.created_at,
    )


def _to_entry_response(entry: TimeEntry) -> TimeEntryResponse:
    return TimeEntryResponse(
        id=entry.id,
        household_id=entry.household_id,
        tracker_id=entry.tracker_id,
        entry_date=entry.entry_date,
        hours=float(entry.hours),
        note=entry.note,
    )


def _upsert_entry_row(
    db: Session,
    *,
    household_id: uuid.UUID,
    tracker_id: uuid.UUID,
    entry_date: dt.date,
    hours: float,
    note: str,
) -> TimeEntry | None:
    clean_note = note.strip()
    dec_hours = decimal.Decimal(str(round(hours, 4)))
    existing = db.execute(
        select(TimeEntry).where(
            TimeEntry.household_id == household_id,
            TimeEntry.tracker_id == tracker_id,
            TimeEntry.entry_date == entry_date,
        )
    ).scalar_one_or_none()

    if dec_hours == 0 and not clean_note:
        if existing is not None:
            db.delete(existing)
        return None

    if existing is not None:
        existing.hours = dec_hours
        existing.note = clean_note
        return existing

    entry = TimeEntry(
        household_id=household_id,
        tracker_id=tracker_id,
        entry_date=entry_date,
        hours=dec_hours,
        note=clean_note,
    )
    db.add(entry)
    return entry


def _last_full_month_range(today: dt.date) -> tuple[dt.date, dt.date, str]:
    first_of_this = today.replace(day=1)
    last_of_prev = first_of_this - dt.timedelta(days=1)
    first_of_prev = last_of_prev.replace(day=1)
    return first_of_prev, last_of_prev, first_of_prev.strftime("%B %Y")


def _safe_filename(text: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9_-]+", "-", text.strip().lower()).strip("-")
    return slug or "tracker"


@router.get("", response_model=list[TimeTrackerResponse])
def list_time_trackers(
    ctx: Annotated[RequestContext, Depends(get_ctx)],
    db: Annotated[Session, Depends(get_db)],
) -> list[TimeTrackerResponse]:
    trackers = list(
        db.execute(
            select(TimeTracker)
            .where(visibility_clause(TimeTracker, ctx))
            .order_by(TimeTracker.name.asc())
        )
        .scalars()
        .all()
    )
    if not trackers:
        return []

    today = dt.date.today()
    month_start = today.replace(day=1)
    tracker_ids = [t.id for t in trackers]
    totals_rows = db.execute(
        select(TimeEntry.tracker_id, func.coalesce(func.sum(TimeEntry.hours), 0))
        .where(
            TimeEntry.household_id == ctx.household_id,
            TimeEntry.tracker_id.in_(tracker_ids),
            TimeEntry.entry_date >= month_start,
            TimeEntry.entry_date <= today,
        )
        .group_by(TimeEntry.tracker_id)
    ).all()
    totals_map = {tid: float(total) for tid, total in totals_rows}
    return [_to_tracker_response(t, totals_map.get(t.id, 0.0)) for t in trackers]


@router.post("", response_model=TimeTrackerResponse, status_code=status.HTTP_201_CREATED)
def create_time_tracker(
    payload: TimeTrackerCreate,
    ctx: Annotated[RequestContext, Depends(get_ctx)],
    db: Annotated[Session, Depends(get_db)],
) -> TimeTrackerResponse:
    name = payload.name.strip()
    if not name:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Tracker name cannot be blank",
        )
    tracker = TimeTracker(
        household_id=ctx.household_id,
        owner_id=ctx.user_id,
        visibility=payload.visibility,
        name=name,
        colour=payload.colour,
        unit=payload.unit.strip() or "h",
    )
    db.add(tracker)
    db.commit()
    db.refresh(tracker)
    return _to_tracker_response(tracker, 0.0)


@router.patch("/{tracker_id}", response_model=TimeTrackerResponse)
def update_time_tracker(
    tracker_id: uuid.UUID,
    payload: TimeTrackerUpdate,
    ctx: Annotated[RequestContext, Depends(get_ctx)],
    db: Annotated[Session, Depends(get_db)],
) -> TimeTrackerResponse:
    tracker = _get_owned_tracker_or_error(db, ctx, tracker_id)
    updates = payload.model_dump(exclude_unset=True)
    if "name" in updates and isinstance(updates["name"], str):
        clean_name = updates["name"].strip()
        if not clean_name:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Tracker name cannot be blank",
            )
        updates["name"] = clean_name
    if "unit" in updates and isinstance(updates["unit"], str):
        updates["unit"] = updates["unit"].strip() or "h"
    for key, value in updates.items():
        setattr(tracker, key, value)
    db.commit()
    db.refresh(tracker)

    today = dt.date.today()
    month_total = float(
        db.execute(
            select(func.coalesce(func.sum(TimeEntry.hours), 0)).where(
                TimeEntry.household_id == ctx.household_id,
                TimeEntry.tracker_id == tracker.id,
                TimeEntry.entry_date >= today.replace(day=1),
                TimeEntry.entry_date <= today,
            )
        ).scalar_one()
    )
    return _to_tracker_response(tracker, month_total)


@router.delete("/{tracker_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_time_tracker(
    tracker_id: uuid.UUID,
    ctx: Annotated[RequestContext, Depends(get_ctx)],
    db: Annotated[Session, Depends(get_db)],
) -> Response:
    tracker = _get_owned_tracker_or_error(db, ctx, tracker_id)
    db.delete(tracker)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{tracker_id}/entries", response_model=list[TimeEntryResponse])
def list_time_entries(
    tracker_id: uuid.UUID,
    ctx: Annotated[RequestContext, Depends(get_ctx)],
    db: Annotated[Session, Depends(get_db)],
    start: Annotated[dt.date | None, Query()] = None,
    end: Annotated[dt.date | None, Query()] = None,
) -> list[TimeEntryResponse]:
    tracker = _get_visible_tracker_or_404(db, ctx, tracker_id)
    today = dt.date.today()
    start_date = start if start is not None else (today - dt.timedelta(days=30))
    end_date = end if end is not None else today

    rows = list(
        db.execute(
            select(TimeEntry)
            .where(
                TimeEntry.household_id == ctx.household_id,
                TimeEntry.tracker_id == tracker.id,
                TimeEntry.entry_date >= start_date,
                TimeEntry.entry_date <= end_date,
            )
            .order_by(TimeEntry.entry_date.desc())
        )
        .scalars()
        .all()
    )
    return [_to_entry_response(row) for row in rows]


@router.put("/{tracker_id}/entries/{entry_date}", response_model=TimeEntryResponse | None)
def upsert_time_entry(
    tracker_id: uuid.UUID,
    entry_date: dt.date,
    payload: TimeEntryUpsert,
    ctx: Annotated[RequestContext, Depends(get_ctx)],
    db: Annotated[Session, Depends(get_db)],
) -> TimeEntryResponse | None:
    tracker = _get_owned_tracker_or_error(db, ctx, tracker_id)
    row = _upsert_entry_row(
        db,
        household_id=ctx.household_id,
        tracker_id=tracker.id,
        entry_date=entry_date,
        hours=payload.hours,
        note=payload.note,
    )
    db.commit()
    if row is None:
        return None
    db.refresh(row)
    return _to_entry_response(row)


@router.post("/{tracker_id}/entries/bulk", response_model=TimeEntryBulkResponse)
def bulk_set_time_entries(
    tracker_id: uuid.UUID,
    payload: TimeEntryBulkRequest,
    ctx: Annotated[RequestContext, Depends(get_ctx)],
    db: Annotated[Session, Depends(get_db)],
) -> TimeEntryBulkResponse:
    tracker = _get_owned_tracker_or_error(db, ctx, tracker_id)
    if payload.end_date < payload.start_date:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="end_date must be on or after start_date",
        )
    if (payload.end_date - payload.start_date).days > 366:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Bulk range cannot exceed 366 days",
        )
    updated = 0
    cur = payload.start_date
    while cur <= payload.end_date:
        if not payload.skip_weekends or cur.weekday() < 5:
            _upsert_entry_row(
                db,
                household_id=ctx.household_id,
                tracker_id=tracker.id,
                entry_date=cur,
                hours=payload.hours,
                note=payload.note,
            )
            updated += 1
        cur += dt.timedelta(days=1)
    db.commit()
    return TimeEntryBulkResponse(updated_days=updated)


@router.post("/{tracker_id}/entries/import", response_model=TimeEntryImportResponse)
def import_time_entries(
    tracker_id: uuid.UUID,
    items: list[TimeEntryImportItem],
    ctx: Annotated[RequestContext, Depends(get_ctx)],
    db: Annotated[Session, Depends(get_db)],
) -> TimeEntryImportResponse:
    tracker = _get_owned_tracker_or_error(db, ctx, tracker_id)
    count = 0
    for item in items:
        _upsert_entry_row(
            db,
            household_id=ctx.household_id,
            tracker_id=tracker.id,
            entry_date=item.date,
            hours=item.hours,
            note=item.note or "",
        )
        count += 1
    db.commit()
    return TimeEntryImportResponse(imported_count=count)


@router.get("/{tracker_id}/export.json")
def export_time_entries_json(
    tracker_id: uuid.UUID,
    ctx: Annotated[RequestContext, Depends(get_ctx)],
    db: Annotated[Session, Depends(get_db)],
) -> list[dict[str, object]]:
    tracker = _get_visible_tracker_or_404(db, ctx, tracker_id)
    rows = list(
        db.execute(
            select(TimeEntry)
            .where(
                TimeEntry.household_id == ctx.household_id,
                TimeEntry.tracker_id == tracker.id,
            )
            .order_by(TimeEntry.entry_date.asc())
        )
        .scalars()
        .all()
    )
    return [
        {
            "date": row.entry_date.isoformat(),
            "hours": float(row.hours),
            **({"note": row.note} if row.note else {}),
        }
        for row in rows
    ]


@router.get("/{tracker_id}/export.xlsx")
def export_time_entries_xlsx(
    tracker_id: uuid.UUID,
    ctx: Annotated[RequestContext, Depends(get_ctx)],
    db: Annotated[Session, Depends(get_db)],
    start: Annotated[dt.date | None, Query()] = None,
    end: Annotated[dt.date | None, Query()] = None,
    label: Annotated[str | None, Query()] = None,
) -> StreamingResponse:
    tracker = _get_visible_tracker_or_404(db, ctx, tracker_id)
    if start is not None and end is not None:
        start_date, end_date = start, end
        range_label = label or f"{start.isoformat()} to {end.isoformat()}"
    else:
        start_date, end_date, default_label = _last_full_month_range(dt.date.today())
        range_label = label or default_label

    rows = list(
        db.execute(
            select(TimeEntry)
            .where(
                TimeEntry.household_id == ctx.household_id,
                TimeEntry.tracker_id == tracker.id,
                TimeEntry.entry_date >= start_date,
                TimeEntry.entry_date <= end_date,
            )
            .order_by(TimeEntry.entry_date.asc())
        )
        .scalars()
        .all()
    )

    wb = Workbook()
    ws = wb.active
    assert ws is not None
    ws.title = tracker.name[:31] or "Time Report"

    ws.merge_cells("A1:D1")
    title_cell = ws["A1"]
    title_cell.value = f"{tracker.name} Report - {range_label}"
    title_cell.font = Font(bold=True, size=14)
    title_cell.alignment = Alignment(horizontal="center")

    header_fill = PatternFill(fill_type="solid", start_color="1E293B", end_color="1E293B")
    header_font = Font(bold=True, color="F8FAFC")
    header_border = Border(bottom=Side(style="thin", color="334155"))

    unit_label = tracker.unit or "h"
    ws.append(["Date", "Day", f"Hours ({unit_label})", "Notes"])
    for cell in ws[2]:
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center")
        cell.border = header_border

    total_hours = 0.0
    for entry in rows:
        hours_val = float(entry.hours)
        ws.append(
            [
                entry.entry_date.strftime("%d/%m/%Y"),
                entry.entry_date.strftime("%A"),
                hours_val,
                entry.note,
            ]
        )
        row_idx = ws.max_row
        ws.cell(row=row_idx, column=1).alignment = Alignment(horizontal="center")
        ws.cell(row=row_idx, column=3).alignment = Alignment(horizontal="center")
        total_hours += hours_val

    ws.append(["", "TOTAL", round(total_hours, 2), ""])
    total_row_idx = ws.max_row
    top_border = Border(top=Side(style="thin"))
    for cell in ws[total_row_idx]:
        cell.font = Font(bold=True)
        cell.border = top_border
    ws.cell(row=total_row_idx, column=2).alignment = Alignment(horizontal="right")
    ws.cell(row=total_row_idx, column=3).alignment = Alignment(horizontal="center")

    ws.column_dimensions["A"].width = 14
    ws.column_dimensions["B"].width = 16
    ws.column_dimensions["C"].width = 12
    ws.column_dimensions["D"].width = 32

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    filename = f"{_safe_filename(tracker.name)}-{_safe_filename(range_label)}.xlsx"
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
