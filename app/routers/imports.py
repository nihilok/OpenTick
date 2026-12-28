from typing import Annotated

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import RequestContext, get_ctx
from app.importers.ticktick_csv import import_ticktick_csv
from app.schemas import ImportSummaryResponse, Visibility

router = APIRouter(prefix="/imports", tags=["imports"])


@router.post("/ticktick-csv", response_model=ImportSummaryResponse)
def import_ticktick_csv_route(
    ctx: Annotated[RequestContext, Depends(get_ctx)],
    db: Annotated[Session, Depends(get_db)],
    file: Annotated[UploadFile, File(...)],
    dry_run: Annotated[bool, Query()] = False,
    visibility: Annotated[Visibility, Query()] = "household",
) -> ImportSummaryResponse:
    raw_bytes = file.file.read()
    try:
        content = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="CSV file must be UTF-8 encoded",
        ) from exc

    summary = import_ticktick_csv(
        db,
        ctx,
        content,
        dry_run=dry_run,
        visibility=visibility,
    )
    return ImportSummaryResponse(
        dry_run=summary.dry_run,
        total_rows=summary.total_rows,
        created_tasks=summary.created_tasks,
        skipped_tasks=summary.skipped_tasks,
        created_lists=summary.created_lists,
        created_tags=summary.created_tags,
        lists_preview=summary.lists_preview,
        tags_preview=summary.tags_preview,
    )
