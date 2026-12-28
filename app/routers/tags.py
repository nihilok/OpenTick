from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import RequestContext, get_ctx
from app.models import Tag
from app.schemas import TagCreate, TagResponse

router = APIRouter(prefix="/tags", tags=["tags"])


@router.get("", response_model=list[TagResponse])
def get_tags(
    ctx: Annotated[RequestContext, Depends(get_ctx)],
    db: Annotated[Session, Depends(get_db)],
) -> list[TagResponse]:
    rows = (
        db.execute(select(Tag).where(Tag.household_id == ctx.household_id).order_by(Tag.name.asc()))
        .scalars()
        .all()
    )
    return [TagResponse.model_validate(row) for row in rows]


@router.post("", response_model=TagResponse, status_code=status.HTTP_201_CREATED)
def create_tag(
    payload: TagCreate,
    ctx: Annotated[RequestContext, Depends(get_ctx)],
    db: Annotated[Session, Depends(get_db)],
) -> TagResponse:
    tag = Tag(household_id=ctx.household_id, name=payload.name.strip())
    db.add(tag)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A tag with this name already exists in the household",
        ) from exc
    db.refresh(tag)
    return TagResponse.model_validate(tag)
