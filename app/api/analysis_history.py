from typing import Literal

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    status,
)
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.analysis_history import (
    UrlAnalysisHistoryDetail,
    UrlAnalysisHistoryPage,
)
from app.services.analysis_history_query_service import (
    get_url_analysis_by_id,
    list_url_analyses,
)


router = APIRouter(
    prefix="/api/v1/analyses",
    tags=["История анализов"],
)


@router.get(
    "",
    response_model=UrlAnalysisHistoryPage,
    summary="Получить историю URL-анализов",
)
def get_analysis_history(
    page: int = Query(
        default=1,
        ge=1,
    ),
    page_size: int = Query(
        default=20,
        ge=1,
        le=100,
    ),
    risk_level: Literal[
        "low",
        "medium",
        "high",
    ] | None = Query(
        default=None
    ),
    domain: str | None = Query(
        default=None,
        max_length=253,
    ),
    database: Session = Depends(
        get_db
    ),
) -> UrlAnalysisHistoryPage:
    """
    Возвращает историю с пагинацией
    и необязательными фильтрами.
    """

    return list_url_analyses(
        database=database,
        page=page,
        page_size=page_size,
        risk_level=risk_level,
        domain_query=domain,
    )


@router.get(
    "/{analysis_id}",
    response_model=UrlAnalysisHistoryDetail,
    summary="Получить анализ по ID",
)
def get_analysis_detail(
    analysis_id: str,
    database: Session = Depends(
        get_db
    ),
) -> UrlAnalysisHistoryDetail:
    """
    Возвращает сохранённый подробный отчёт.
    """

    result = get_url_analysis_by_id(
        database=database,
        analysis_id=analysis_id,
    )

    if result is None:
        raise HTTPException(
            status_code=(
                status.HTTP_404_NOT_FOUND
            ),
            detail=(
                "Анализ с указанным ID "
                "не найден."
            ),
        )

    return result