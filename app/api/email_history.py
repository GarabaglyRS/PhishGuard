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
from app.schemas.email_analysis_history import (
    EmailAnalysisHistoryDetail,
    EmailAnalysisHistoryPage,
)
from app.services.email_analysis_history_query_service import (
    get_email_analysis_by_id,
    list_email_analyses,
)


router = APIRouter(
    prefix="/api/v1/email-analyses",
    tags=["История анализа писем"],
)


@router.get(
    "",
    response_model=EmailAnalysisHistoryPage,
    summary="Получить историю анализов писем",
)
def list_email_analysis_history(
    page: int = Query(
        default=1,
        ge=1,
    ),

    page_size: int = Query(
        default=20,
        ge=1,
        le=100,
    ),

    risk_level: str | None = Query(
        default=None,
    ),

    has_urls: bool | None = Query(
        default=None,
    ),

    has_attachments: bool | None = Query(
        default=None,
    ),

    database: Session = Depends(
        get_db
    ),
) -> EmailAnalysisHistoryPage:

    return list_email_analyses(
        database=database,
        page=page,
        page_size=page_size,
        risk_level=risk_level,
        has_urls=has_urls,
        has_attachments=has_attachments,
    )


@router.get(
    "/{analysis_id}",
    response_model=EmailAnalysisHistoryDetail,
    summary="Получить сохранённый анализ письма",
)
def get_email_analysis_history_detail(
    analysis_id: str,

    database: Session = Depends(
        get_db
    ),
) -> EmailAnalysisHistoryDetail:

    analysis = get_email_analysis_by_id(
        database=database,
        analysis_id=analysis_id,
    )

    if analysis is None:
        raise HTTPException(
            status_code=(
                status.HTTP_404_NOT_FOUND
            ),
            detail=(
                "Анализ письма "
                "с указанным ID не найден."
            ),
        )

    return analysis