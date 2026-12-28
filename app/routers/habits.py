import datetime as dt
import uuid
from typing import Annotated, cast

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import RequestContext, get_ctx, visibility_clause
from app.habits_stats import compute_habit_stats
from app.models import Habit, HabitLog
from app.schemas import (
    HabitCreate,
    HabitHeatmapEntry,
    HabitLogResponse,
    HabitLogStatus,
    HabitLogUpsert,
    HabitResponse,
    HabitStatsResponse,
    HabitUpdate,
)

router = APIRouter(prefix="/habits", tags=["habits"])


def _get_owned_habit_or_error(db: Session, ctx: RequestContext, habit_id: uuid.UUID) -> Habit:
    habit = db.execute(
        select(Habit).where(
            Habit.id == habit_id,
            visibility_clause(Habit, ctx),
        )
    ).scalar_one_or_none()
    if habit is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Habit not found")
    if habit.owner_id != ctx.user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the habit owner can perform this action",
        )
    return habit


@router.get("", response_model=list[HabitResponse])
def list_habits(
    ctx: Annotated[RequestContext, Depends(get_ctx)],
    db: Annotated[Session, Depends(get_db)],
) -> list[HabitResponse]:
    rows = (
        db.execute(select(Habit).where(visibility_clause(Habit, ctx)).order_by(Habit.name.asc()))
        .scalars()
        .all()
    )
    return [HabitResponse.model_validate(row) for row in rows]


@router.post("", response_model=HabitResponse, status_code=status.HTTP_201_CREATED)
def create_habit(
    payload: HabitCreate,
    ctx: Annotated[RequestContext, Depends(get_ctx)],
    db: Annotated[Session, Depends(get_db)],
) -> HabitResponse:
    habit = Habit(
        household_id=ctx.household_id,
        owner_id=ctx.user_id,
        visibility=payload.visibility,
        name=payload.name.strip(),
        kind=payload.kind,
        target_type=payload.target_type,
        target_value=payload.target_value,
        frequency_config=payload.frequency_config,
    )
    db.add(habit)
    db.commit()
    db.refresh(habit)
    return HabitResponse.model_validate(habit)


@router.patch("/{habit_id}", response_model=HabitResponse)
def update_habit(
    habit_id: uuid.UUID,
    payload: HabitUpdate,
    ctx: Annotated[RequestContext, Depends(get_ctx)],
    db: Annotated[Session, Depends(get_db)],
) -> HabitResponse:
    habit = _get_owned_habit_or_error(db, ctx, habit_id)
    updates = payload.model_dump(exclude_unset=True)
    if "name" in updates and isinstance(updates["name"], str):
        updates["name"] = updates["name"].strip()
    for key, value in updates.items():
        setattr(habit, key, value)
    db.commit()
    db.refresh(habit)
    return HabitResponse.model_validate(habit)


@router.delete("/{habit_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_habit(
    habit_id: uuid.UUID,
    ctx: Annotated[RequestContext, Depends(get_ctx)],
    db: Annotated[Session, Depends(get_db)],
) -> Response:
    habit = _get_owned_habit_or_error(db, ctx, habit_id)
    db.delete(habit)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{habit_id}/logs", response_model=HabitLogResponse)
def upsert_habit_log(
    habit_id: uuid.UUID,
    payload: HabitLogUpsert,
    ctx: Annotated[RequestContext, Depends(get_ctx)],
    db: Annotated[Session, Depends(get_db)],
) -> HabitLogResponse:
    habit = _get_owned_habit_or_error(db, ctx, habit_id)
    existing = db.execute(
        select(HabitLog).where(
            HabitLog.household_id == ctx.household_id,
            HabitLog.habit_id == habit.id,
            HabitLog.log_date == payload.log_date,
        )
    ).scalar_one_or_none()
    if existing is not None:
        existing.status = payload.status
        existing.value = payload.value
        db.commit()
        db.refresh(existing)
        return HabitLogResponse.model_validate(existing)

    log = HabitLog(
        household_id=ctx.household_id,
        habit_id=habit.id,
        log_date=payload.log_date,
        value=payload.value,
        status=payload.status,
    )
    db.add(log)
    db.commit()
    db.refresh(log)
    return HabitLogResponse.model_validate(log)


@router.get("/{habit_id}/stats", response_model=HabitStatsResponse)
def get_habit_stats(
    habit_id: uuid.UUID,
    ctx: Annotated[RequestContext, Depends(get_ctx)],
    db: Annotated[Session, Depends(get_db)],
    as_of: Annotated[dt.date | None, Query()] = None,
) -> HabitStatsResponse:
    habit = _get_owned_habit_or_error(db, ctx, habit_id)
    logs = list(
        db.execute(
            select(HabitLog)
            .where(
                HabitLog.household_id == ctx.household_id,
                HabitLog.habit_id == habit.id,
            )
            .order_by(HabitLog.log_date.asc())
        )
        .scalars()
        .all()
    )
    stats = compute_habit_stats(logs, as_of=as_of)
    return HabitStatsResponse(
        habit_id=habit.id,
        current_streak=stats.current_streak,
        longest_streak=stats.longest_streak,
        total_done=stats.total_done,
        total_skipped=stats.total_skipped,
        total_missed=stats.total_missed,
        completion_rate=stats.completion_rate,
        heatmap=[
            HabitHeatmapEntry(date=d, status=cast(HabitLogStatus, s), value=v)
            for d, s, v in stats.heatmap
        ],
    )
