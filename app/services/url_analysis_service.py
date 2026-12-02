from sqlalchemy.orm import Session

from app.analyzers.url.analyzer import (
    analyze_url,
)
from app.analyzers.url.schemas import (
    UrlAnalysisResult,
)
from app.services.analysis_history_service import (
    save_url_analysis,
)


def analyze_and_store_url(
    *,
    raw_url: str,
    database: Session,
) -> UrlAnalysisResult:
    """
    Выполняет URL-анализ и сохраняет
    результат в истории.
    """

    result = analyze_url(
        raw_url
    )

    record = save_url_analysis(
        result=result,
        database=database,
    )

    # Pydantic-модели не изменяем напрямую.
    # Создаём копию с присвоенным ID.
    return result.model_copy(
        update={
            "analysis_id": record.id,
        }
    )