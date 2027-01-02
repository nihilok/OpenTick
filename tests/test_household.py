import uuid
from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException

from app.deps import RequestContext
from app.routers.household import add_member, remove_member
from app.schemas import HouseholdMemberCreate


def test_add_member_requires_owner() -> None:
    ctx = RequestContext(
        user_id=uuid.uuid7(),
        household_id=uuid.uuid7(),
        role="member",
    )
    payload = HouseholdMemberCreate(
        email="new@example.com",
        display_name="New User",
        password="strongpassword123",
    )
    with pytest.raises(HTTPException) as exc:
        add_member(payload, ctx, MagicMock())
    assert exc.value.status_code == 403


def test_remove_member_requires_owner_and_blocks_self() -> None:
    user_id = uuid.uuid7()
    hh_id = uuid.uuid7()
    member_ctx = RequestContext(user_id=user_id, household_id=hh_id, role="member")
    with pytest.raises(HTTPException) as exc:
        remove_member(uuid.uuid7(), member_ctx, MagicMock())
    assert exc.value.status_code == 403

    owner_ctx = RequestContext(user_id=user_id, household_id=hh_id, role="owner")
    with pytest.raises(HTTPException) as exc_self:
        remove_member(user_id, owner_ctx, MagicMock())
    assert exc_self.value.status_code == 400
