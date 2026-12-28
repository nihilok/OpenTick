from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import RequestContext, get_ctx
from app.models import Task
from app.routers.tasks import serialize_tasks
from app.schemas import MatrixResponse, TaskResponse

router = APIRouter(prefix="/matrix", tags=["matrix"])


@router.get("", response_model=MatrixResponse)
def get_matrix(
    ctx: Annotated[RequestContext, Depends(get_ctx)],
    db: Annotated[Session, Depends(get_db)],
) -> MatrixResponse:
    rows = list(
        db.execute(
            select(Task)
            .where(
                Task.household_id == ctx.household_id,
                Task.status == "open",
                or_(Task.visibility == "household", Task.owner_id == ctx.user_id),
            )
            .order_by(Task.eisenhower_quadrant.asc(), Task.updated_at.desc())
        )
        .scalars()
        .all()
    )
    buckets: dict[str, list[TaskResponse]] = {"Q1": [], "Q2": [], "Q3": [], "Q4": []}
    for item in serialize_tasks(db, rows):
        buckets[item.eisenhower_quadrant].append(item)
    return MatrixResponse(Q1=buckets["Q1"], Q2=buckets["Q2"], Q3=buckets["Q3"], Q4=buckets["Q4"])
