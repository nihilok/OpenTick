import uuid
from typing import Annotated, cast

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import RequestContext, get_ctx
from app.models import IntegrationConnection, SyncOutbox
from app.schemas import (
    IntegrationAuthState,
    IntegrationProvider,
    IntegrationResponse,
    IntegrationUpdate,
    SyncAcceptedResponse,
)

router = APIRouter(prefix="/integrations", tags=["integrations"])


def _to_response(conn: IntegrationConnection) -> IntegrationResponse:
    return IntegrationResponse(
        id=conn.id,
        household_id=conn.household_id,
        provider=cast(IntegrationProvider, conn.provider),
        config_json=conn.config_json,
        enabled=conn.enabled,
        auth_state=cast(IntegrationAuthState, conn.auth_state),
        has_secret_ref=bool(conn.secret_ref),
    )


@router.get("", response_model=list[IntegrationResponse])
def list_integrations(
    ctx: Annotated[RequestContext, Depends(get_ctx)],
    db: Annotated[Session, Depends(get_db)],
) -> list[IntegrationResponse]:
    rows = (
        db.execute(
            select(IntegrationConnection)
            .where(IntegrationConnection.household_id == ctx.household_id)
            .order_by(IntegrationConnection.provider.asc())
        )
        .scalars()
        .all()
    )
    return [_to_response(row) for row in rows]


@router.patch("/{connection_id}", response_model=IntegrationResponse)
def update_integration(
    connection_id: uuid.UUID,
    payload: IntegrationUpdate,
    ctx: Annotated[RequestContext, Depends(get_ctx)],
    db: Annotated[Session, Depends(get_db)],
) -> IntegrationResponse:
    if ctx.role != "owner":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only household owners can update integrations",
        )
    conn = db.execute(
        select(IntegrationConnection).where(
            IntegrationConnection.id == connection_id,
            IntegrationConnection.household_id == ctx.household_id,
        )
    ).scalar_one_or_none()
    if conn is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Integration not found")

    if payload.config_json is not None:
        conn.config_json = payload.config_json
    if payload.enabled is not None:
        conn.enabled = payload.enabled
        if not payload.enabled:
            conn.auth_state = "disabled"
        elif conn.auth_state == "disabled":
            conn.auth_state = "ok"

    db.commit()
    db.refresh(conn)
    return _to_response(conn)


@router.post(
    "/{connection_id}/sync",
    response_model=SyncAcceptedResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def trigger_sync(
    connection_id: uuid.UUID,
    ctx: Annotated[RequestContext, Depends(get_ctx)],
    db: Annotated[Session, Depends(get_db)],
) -> SyncAcceptedResponse:
    conn = db.execute(
        select(IntegrationConnection).where(
            IntegrationConnection.id == connection_id,
            IntegrationConnection.household_id == ctx.household_id,
        )
    ).scalar_one_or_none()
    if conn is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Integration not found")

    pending = db.execute(
        select(func.count(SyncOutbox.id)).where(
            SyncOutbox.household_id == ctx.household_id,
            SyncOutbox.connection_id == conn.id,
            SyncOutbox.locked_at.is_(None),
        )
    ).scalar_one()
    return SyncAcceptedResponse(
        connection_id=conn.id,
        pending_outbox_count=pending,
    )
