import datetime as dt
import uuid
from dataclasses import dataclass
from typing import Annotated, Any

from fastapi import Depends, Header, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import ColumnElement, and_, or_, select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import HouseholdMember, SessionToken, User
from app.security import hash_token

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/token", auto_error=False)


@dataclass(frozen=True, slots=True)
class RequestContext:
    user_id: uuid.UUID
    household_id: uuid.UUID
    role: str


def visibility_clause(model: Any, ctx: RequestContext) -> ColumnElement[bool]:
    """Enforce household scoping and private/household visibility."""
    return and_(
        model.household_id == ctx.household_id,
        or_(model.visibility == "household", model.owner_id == ctx.user_id),
    )


def _extract_bearer_token(authorization: str | None) -> str:
    if not authorization:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing bearer token",
        )
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authorization header",
        )
    return token.strip()


def _as_utc(value: dt.datetime) -> dt.datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=dt.UTC)
    return value.astimezone(dt.UTC)


def get_ctx(
    db: Annotated[Session, Depends(get_db)],
    raw_token: Annotated[str | None, Depends(oauth2_scheme)] = None,
    x_household_id: Annotated[uuid.UUID | None, Header(alias="X-Household-Id")] = None,
) -> RequestContext:
    if not raw_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing bearer token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    token_hash = hash_token(raw_token)

    row = db.execute(
        select(SessionToken, User)
        .join(User, User.id == SessionToken.user_id)
        .where(SessionToken.token_hash == token_hash)
    ).first()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
        )

    session_row, user = row
    if not user.is_active or _as_utc(session_row.expires_at) <= dt.datetime.now(dt.UTC):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
        )

    target_household_id = x_household_id if x_household_id is not None else session_row.household_id
    membership = db.execute(
        select(HouseholdMember).where(
            HouseholdMember.household_id == target_household_id,
            HouseholdMember.user_id == user.id,
        )
    ).scalar_one_or_none()
    if membership is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not a member of the requested household",
        )

    return RequestContext(
        user_id=user.id,
        household_id=membership.household_id,
        role=membership.role,
    )
