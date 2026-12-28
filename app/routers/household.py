from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import RequestContext, get_ctx
from app.models import HouseholdMember, User
from app.schemas import HouseholdMemberResponse

router = APIRouter(prefix="/household", tags=["household"])


@router.get("/members", response_model=list[HouseholdMemberResponse])
def list_members(
    ctx: Annotated[RequestContext, Depends(get_ctx)],
    db: Annotated[Session, Depends(get_db)],
) -> list[HouseholdMemberResponse]:
    rows = db.execute(
        select(User, HouseholdMember)
        .join(HouseholdMember, HouseholdMember.user_id == User.id)
        .where(HouseholdMember.household_id == ctx.household_id)
        .order_by(HouseholdMember.joined_at.asc())
    ).all()
    return [
        HouseholdMemberResponse(
            user_id=user.id,
            email=user.email,
            display_name=user.display_name,
            role=membership.role,
            joined_at=membership.joined_at,
        )
        for user, membership in rows
    ]
