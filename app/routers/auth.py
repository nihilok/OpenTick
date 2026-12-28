import datetime as dt
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Response, status
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.deps import RequestContext, get_ctx
from app.models import Household, HouseholdMember, SessionToken, User
from app.schemas import AuthMeResponse, LoginRequest, LoginResponse, UserResponse
from app.security import generate_opaque_token, hash_token, verify_password

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=LoginResponse)
def login(payload: LoginRequest, db: Annotated[Session, Depends(get_db)]) -> LoginResponse:
    user = db.execute(select(User).where(User.email == payload.email.lower())).scalar_one_or_none()
    if (
        user is None
        or not user.is_active
        or user.password_hash is None
        or not verify_password(user.password_hash, payload.password)
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    membership = db.execute(
        select(HouseholdMember)
        .where(HouseholdMember.user_id == user.id)
        .order_by(HouseholdMember.joined_at.asc())
    ).scalar_one_or_none()
    if membership is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User is not a member of any household",
        )

    settings = get_settings()
    raw_token = generate_opaque_token()
    expires_at = dt.datetime.now(dt.UTC) + dt.timedelta(hours=settings.session_ttl_hours)

    db.add(
        SessionToken(
            token_hash=hash_token(raw_token),
            user_id=user.id,
            household_id=membership.household_id,
            expires_at=expires_at,
        )
    )
    db.commit()

    return LoginResponse(access_token=raw_token, expires_at=expires_at)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    _ctx: Annotated[RequestContext, Depends(get_ctx)],
    db: Annotated[Session, Depends(get_db)],
    authorization: Annotated[str | None, Header()] = None,
) -> Response:
    if authorization:
        _, _, raw_token = authorization.partition(" ")
        db.execute(delete(SessionToken).where(SessionToken.token_hash == hash_token(raw_token)))
        db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/me", response_model=AuthMeResponse)
def me(
    ctx: Annotated[RequestContext, Depends(get_ctx)],
    db: Annotated[Session, Depends(get_db)],
) -> AuthMeResponse:
    row = db.execute(
        select(User, Household)
        .join(HouseholdMember, HouseholdMember.user_id == User.id)
        .join(Household, Household.id == HouseholdMember.household_id)
        .where(
            User.id == ctx.user_id,
            Household.id == ctx.household_id,
        )
    ).first()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Account not found")

    user, household = row
    return AuthMeResponse(
        user=UserResponse.model_validate(user),
        household_id=household.id,
        household_name=household.name,
        role=ctx.role,
    )
