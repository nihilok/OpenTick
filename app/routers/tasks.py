import datetime as dt
import uuid
from typing import Annotated, Literal, cast

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import delete, or_, select
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import RequestContext, get_ctx
from app.models import ExternalLink, HouseholdMember, SyncOutbox, Tag, Task, TaskList, TaskTag
from app.recurrence import next_repeat_date
from app.schemas import (
    EisenhowerQuadrant,
    TaskCreate,
    TaskRepeatRule,
    TaskResponse,
    TaskStatus,
    TaskUpdate,
    Visibility,
)
from app.sync_outbox import (
    apply_task_update_with_outbox,
    compute_task_payload_hash,
    enqueue_outbox_for_connections,
    task_payload_json,
)

router = APIRouter(prefix="/tasks", tags=["tasks"])


def serialize_tasks(db: Session, tasks: list[Task]) -> list[TaskResponse]:
    if not tasks:
        return []
    task_ids = [t.id for t in tasks]
    household_id = tasks[0].household_id
    tag_rows = db.execute(
        select(TaskTag.task_id, TaskTag.tag_id).where(
            TaskTag.household_id == household_id,
            TaskTag.task_id.in_(task_ids),
        )
    ).all()
    tags_by_task: dict[uuid.UUID, list[uuid.UUID]] = {}
    for task_id, tag_id in tag_rows:
        tags_by_task.setdefault(task_id, []).append(tag_id)

    return [
        TaskResponse(
            id=t.id,
            household_id=t.household_id,
            owner_id=t.owner_id,
            assignee_id=t.assignee_id,
            list_id=t.list_id,
            visibility=cast(Visibility, t.visibility),
            title=t.title,
            notes=t.notes,
            urgency=t.urgency,
            importance=t.importance,
            status=cast(TaskStatus, t.status),
            due_date=t.due_date,
            due_time=t.due_time,
            repeat_rule=(
                TaskRepeatRule.model_validate(t.repeat_rule) if t.repeat_rule is not None else None
            ),
            payload_hash=t.payload_hash,
            eisenhower_quadrant=cast(EisenhowerQuadrant, t.eisenhower_quadrant),
            priority_score=t.priority_score,
            is_actionable=t.is_actionable,
            updated_at=t.updated_at,
            tag_ids=sorted(tags_by_task.get(t.id, [])),
        )
        for t in tasks
    ]


def _get_visible_task_or_404(db: Session, ctx: RequestContext, task_id: uuid.UUID) -> Task:
    task = db.execute(
        select(Task).where(
            Task.id == task_id,
            Task.household_id == ctx.household_id,
            or_(Task.visibility == "household", Task.owner_id == ctx.user_id),
        )
    ).scalar_one_or_none()
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")
    return task


def _validate_references(
    db: Session,
    ctx: RequestContext,
    *,
    list_id: uuid.UUID | None,
    assignee_id: uuid.UUID | None,
    tag_ids: list[uuid.UUID] | None,
) -> None:
    if list_id is not None:
        task_list = db.execute(
            select(TaskList).where(
                TaskList.id == list_id,
                TaskList.household_id == ctx.household_id,
                or_(TaskList.visibility == "household", TaskList.owner_id == ctx.user_id),
            )
        ).scalar_one_or_none()
        if task_list is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="List not found")

    if assignee_id is not None:
        member = db.execute(
            select(HouseholdMember).where(
                HouseholdMember.household_id == ctx.household_id,
                HouseholdMember.user_id == assignee_id,
            )
        ).scalar_one_or_none()
        if member is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Assignee is not a member of this household",
            )

    if tag_ids:
        unique_ids = set(tag_ids)
        found = (
            db.execute(
                select(Tag.id).where(
                    Tag.household_id == ctx.household_id,
                    Tag.id.in_(unique_ids),
                )
            )
            .scalars()
            .all()
        )
        if len(found) != len(unique_ids):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tag not found")


@router.get("", response_model=list[TaskResponse])
def list_tasks(
    ctx: Annotated[RequestContext, Depends(get_ctx)],
    db: Annotated[Session, Depends(get_db)],
    list_id: Annotated[uuid.UUID | None, Query()] = None,
    status_filter: Annotated[Literal["open", "done", "archived"] | None, Query(alias="status")] = (
        None
    ),
    due_date: Annotated[dt.date | None, Query()] = None,
) -> list[TaskResponse]:
    stmt = select(Task).where(
        Task.household_id == ctx.household_id,
        or_(Task.visibility == "household", Task.owner_id == ctx.user_id),
    )
    if list_id is not None:
        stmt = stmt.where(Task.list_id == list_id)
    if status_filter is not None:
        stmt = stmt.where(Task.status == status_filter)
    if due_date is not None:
        stmt = stmt.where(Task.due_date == due_date)

    rows = list(
        db.execute(
            stmt.order_by(
                Task.due_date.asc().nulls_first(),
                Task.due_time.asc().nulls_first(),
                Task.updated_at.desc(),
            )
        )
        .scalars()
        .all()
    )
    return serialize_tasks(db, rows)


@router.get("/{task_id}", response_model=TaskResponse)
def get_task(
    task_id: uuid.UUID,
    ctx: Annotated[RequestContext, Depends(get_ctx)],
    db: Annotated[Session, Depends(get_db)],
) -> TaskResponse:
    task = _get_visible_task_or_404(db, ctx, task_id)
    return serialize_tasks(db, [task])[0]


@router.post("", response_model=TaskResponse, status_code=status.HTTP_201_CREATED)
def create_task(
    payload: TaskCreate,
    ctx: Annotated[RequestContext, Depends(get_ctx)],
    db: Annotated[Session, Depends(get_db)],
) -> TaskResponse:
    _validate_references(
        db,
        ctx,
        list_id=payload.list_id,
        assignee_id=payload.assignee_id,
        tag_ids=payload.tag_ids,
    )
    title = payload.title.strip()
    payload_hash = compute_task_payload_hash(
        title=title,
        notes=payload.notes,
        status=payload.status,
        due_date=payload.due_date,
        due_time=payload.due_time,
        list_id=payload.list_id,
        assignee_id=payload.assignee_id,
        visibility=payload.visibility,
        urgency=payload.urgency,
        importance=payload.importance,
    )

    task = Task(
        household_id=ctx.household_id,
        owner_id=ctx.user_id,
        assignee_id=payload.assignee_id,
        list_id=payload.list_id,
        visibility=payload.visibility,
        title=title,
        notes=payload.notes,
        urgency=payload.urgency,
        importance=payload.importance,
        status=payload.status,
        due_date=payload.due_date,
        due_time=payload.due_time,
        repeat_rule=(payload.repeat_rule.model_dump() if payload.repeat_rule is not None else None),
        payload_hash=payload_hash,
    )
    db.add(task)
    db.flush()

    for tag_id in set(payload.tag_ids):
        db.add(TaskTag(household_id=ctx.household_id, task_id=task.id, tag_id=tag_id))

    if task.visibility == "household":
        enqueue_outbox_for_connections(
            db,
            household_id=ctx.household_id,
            entity_id=task.id,
            op="upsert",
            payload_hash=payload_hash,
            payload_json=task_payload_json(task),
        )
    db.commit()
    db.refresh(task)
    return serialize_tasks(db, [task])[0]


@router.patch("/{task_id}", response_model=TaskResponse)
def update_task(
    task_id: uuid.UUID,
    payload: TaskUpdate,
    ctx: Annotated[RequestContext, Depends(get_ctx)],
    db: Annotated[Session, Depends(get_db)],
) -> TaskResponse:
    task = _get_visible_task_or_404(db, ctx, task_id)
    updates = payload.model_dump(exclude_unset=True)
    tag_ids = updates.pop("tag_ids", None)

    _validate_references(
        db,
        ctx,
        list_id=updates.get("list_id"),
        assignee_id=updates.get("assignee_id"),
        tag_ids=tag_ids,
    )

    if "title" in updates and isinstance(updates["title"], str):
        updates["title"] = updates["title"].strip()

    has_repeat_update = "repeat_rule" in updates
    repeat_rule_value = updates.pop("repeat_rule", None)
    effective_repeat = repeat_rule_value if has_repeat_update else task.repeat_rule

    # Repeating tasks advance to the next scheduled occurrence instead of closing.
    if updates.get("status") == "done" and task.status != "done" and effective_repeat is not None:
        base_due = updates.get("due_date", task.due_date)
        updates["due_date"] = next_repeat_date(base_due, effective_repeat)
        updates["status"] = "open"
        updates["notified_at"] = None

    if has_repeat_update:
        task.repeat_rule = repeat_rule_value
        db.flush()

    if updates:
        apply_task_update_with_outbox(db, task=task, updates=updates)

    if tag_ids is not None:
        db.execute(
            delete(TaskTag).where(
                TaskTag.household_id == ctx.household_id,
                TaskTag.task_id == task.id,
            )
        )
        for tag_id in set(tag_ids):
            db.add(TaskTag(household_id=ctx.household_id, task_id=task.id, tag_id=tag_id))

    db.commit()
    db.refresh(task)
    return serialize_tasks(db, [task])[0]


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(
    task_id: uuid.UUID,
    ctx: Annotated[RequestContext, Depends(get_ctx)],
    db: Annotated[Session, Depends(get_db)],
) -> Response:
    task = _get_visible_task_or_404(db, ctx, task_id)
    # Drop stale pending upsert/complete outbox rows so a deleted task is never pushed.
    db.execute(
        delete(SyncOutbox).where(
            SyncOutbox.household_id == ctx.household_id,
            SyncOutbox.entity_id == task.id,
            SyncOutbox.op.in_(("upsert", "complete")),
        )
    )
    if task.visibility == "household":
        # Capture remote_id BEFORE db.delete(task) cascades external_links away.
        links = (
            db.execute(
                select(ExternalLink).where(
                    ExternalLink.household_id == ctx.household_id,
                    ExternalLink.local_task_id == task.id,
                )
            )
            .scalars()
            .all()
        )
        if links:
            for link in links:
                db.add(
                    SyncOutbox(
                        household_id=ctx.household_id,
                        connection_id=link.connection_id,
                        entity_id=task.id,
                        op="delete",
                        payload_hash=task.payload_hash,
                        payload_json={"id": str(task.id), "remote_id": link.remote_id},
                    )
                )
        else:
            enqueue_outbox_for_connections(
                db,
                household_id=ctx.household_id,
                entity_id=task.id,
                op="delete",
                payload_hash=task.payload_hash,
                payload_json={"id": str(task.id)},
            )
    db.delete(task)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
