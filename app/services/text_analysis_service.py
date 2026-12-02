from sqlalchemy.orm import Session

from app.analyzers.text.analyzer import (
    analyze_text,
)
from app.analyzers.text.schemas import (
    TextAnalysisResult,
)
from app.services.analysis_history_service import (
    save_text_analysis,
)


def analyze_and_store_text(
    *,
    raw_text: str,
    database: Session,
) -> TextAnalysisResult:
    """
    Анализирует сообщение и сохраняет
    безопасный результат в истории.
    """

    result = analyze_text(
        raw_text
    )

    record = save_text_analysis(
        result=result,
        database=database,
    )

    return result.model_copy(
        update={
            "analysis_id": record.id,
        }
    )