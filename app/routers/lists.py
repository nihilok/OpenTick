from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import RequestContext, get_ctx
from app.models import TaskList
from app.schemas import ListCreate, ListResponse

router = APIRouter(prefix="/lists", tags=["lists"])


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
    return [ListResponse.model_validate(row) for row in rows]


@router.post("", response_model=ListResponse, status_code=status.HTTP_201_CREATED)
def create_list(
    payload: ListCreate,
    ctx: Annotated[RequestContext, Depends(get_ctx)],
    db: Annotated[Session, Depends(get_db)],
) -> ListResponse:
    task_list = TaskList(
        household_id=ctx.household_id,
        owner_id=ctx.user_id,
        visibility=payload.visibility,
        name=payload.name.strip(),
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
