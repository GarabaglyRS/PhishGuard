from __future__ import annotations

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    status,
)
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.file_analysis_history import (
    FileAnalysisHistoryDetail,
    FileAnalysisHistoryPage,
)
from app.services.file_analysis_history_query_service import (
    get_file_analysis_by_id,
    list_file_analyses,
)


router = APIRouter(
    prefix="/api/v1/file-analyses",
    tags=["История анализа файлов"],
)


@router.get(
    "",
    response_model=FileAnalysisHistoryPage,
)
def file_analysis_history(
    page: int = Query(
        default=1,
        ge=1,
    ),

    page_size: int = Query(
        default=20,
        ge=1,
        le=100,
    ),

    risk_level: str | None = None,

    has_urls: bool | None = None,

    analysis_limited: bool | None = None,

    database: Session = Depends(
        get_db
    ),
) -> FileAnalysisHistoryPage:

    return list_file_analyses(
        database=database,
        page=page,
        page_size=page_size,
        risk_level=risk_level,
        has_urls=has_urls,
        analysis_limited=analysis_limited,
    )


@router.get(
    "/{analysis_id}",
    response_model=FileAnalysisHistoryDetail,
)
def file_analysis_history_detail(
    analysis_id: str,

    database: Session = Depends(
        get_db
    ),
) -> FileAnalysisHistoryDetail:

    result = get_file_analysis_by_id(
        database=database,
        analysis_id=analysis_id,
    )

    if result is None:
        raise HTTPException(
            status_code=(
                status.HTTP_404_NOT_FOUND
            ),
            detail=(
                "Анализ файла не найден."
            ),
        )

    return result