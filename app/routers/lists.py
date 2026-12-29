import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import RequestContext, get_ctx
from app.models import Task, TaskList
from app.schemas import ListCreate, ListResponse, ListUpdate

router = APIRouter(prefix="/lists", tags=["lists"])


def _is_inbox(name: str) -> bool:
    return name.strip().lower() == "inbox"


def _get_visible_list(db: Session, ctx: RequestContext, list_id: uuid.UUID) -> TaskList:
    task_list = db.execute(
        select(TaskList).where(
            TaskList.id == list_id,
            TaskList.household_id == ctx.household_id,
            or_(TaskList.visibility == "household", TaskList.owner_id == ctx.user_id),
        )
    ).scalar_one_or_none()
    if task_list is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="List not found")
    return task_list


@router.get("", response_model=list[ListResponse])
def get_lists(
    ctx: Annotated[RequestContext, Depends(get_ctx)],
    db: Annotated[Session, Depends(get_db)],
) -> list[ListResponse]:
    rows = (
        db.execute(
            select(TaskList)
            .where(
                TaskList.household_id == ctx.household_id,
                or_(TaskList.visibility == "household", TaskList.owner_id == ctx.user_id),
            )
            .order_by(TaskList.name.asc())
        )
        .scalars()
        .all()
    )
    ordered = sorted(rows, key=lambda r: (0 if _is_inbox(r.name) else 1, r.name.lower()))
    return [ListResponse.model_validate(row) for row in ordered]


@router.post("", response_model=ListResponse, status_code=status.HTTP_201_CREATED)
def create_list(
    payload: ListCreate,
    ctx: Annotated[RequestContext, Depends(get_ctx)],
    db: Annotated[Session, Depends(get_db)],
) -> ListResponse:
    name = payload.name.strip()
    if not name:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="List name cannot be blank",
        )
    task_list = TaskList(
        household_id=ctx.household_id,
        owner_id=ctx.user_id,
        visibility=payload.visibility,
        name=name,
        colour=payload.colour,
    )
    db.add(task_list)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A list with this name already exists in the household",
        ) from exc
    db.refresh(task_list)
    return ListResponse.model_validate(task_list)


@router.patch("/{list_id}", response_model=ListResponse)
def update_list(
    list_id: uuid.UUID,
    payload: ListUpdate,
    ctx: Annotated[RequestContext, Depends(get_ctx)],
    db: Annotated[Session, Depends(get_db)],
) -> ListResponse:
    task_list = _get_visible_list(db, ctx, list_id)
    updates = payload.model_dump(exclude_unset=True)

    if "name" in updates:
        raw_name = updates["name"]
        if raw_name is None or not raw_name.strip():
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="List name cannot be blank",
            )
        new_name = raw_name.strip()
        if _is_inbox(task_list.name) and not _is_inbox(new_name):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="The default Inbox list cannot be renamed",
            )
        task_list.name = new_name

    if "colour" in updates:
        task_list.colour = updates["colour"]

    if "visibility" in updates and updates["visibility"] is not None:
        task_list.visibility = updates["visibility"]

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A list with this name already exists in the household",
        ) from exc
    db.refresh(task_list)
    return ListResponse.model_validate(task_list)


@router.delete("/{list_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_list(
    list_id: uuid.UUID,
    ctx: Annotated[RequestContext, Depends(get_ctx)],
    db: Annotated[Session, Depends(get_db)],
) -> Response:
    task_list = _get_visible_list(db, ctx, list_id)
    if _is_inbox(task_list.name):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The default Inbox list cannot be deleted",
        )
    inbox_id = db.execute(
        select(TaskList.id).where(
            TaskList.household_id == ctx.household_id,
            func.lower(TaskList.name) == "inbox",
        )
    ).scalar_one_or_none()
    db.execute(
        update(Task)
        .where(Task.household_id == ctx.household_id, Task.list_id == task_list.id)
        .values(list_id=inbox_id)
    )
    db.delete(task_list)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
