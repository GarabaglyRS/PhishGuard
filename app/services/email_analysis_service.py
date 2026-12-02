from __future__ import annotations

from sqlalchemy.orm import Session

from app.analyzers.email.analyzer import (
    analyze_email,
)
from app.analyzers.email.schemas import (
    EmailAnalysisResult,
)
from app.services.email_analysis_history_service import (
    save_email_analysis,
)


def analyze_and_store_email(
    *,
    raw_eml: bytes,
    database: Session,
) -> EmailAnalysisResult:
    """
    Анализирует EML и сохраняет
    безопасный результат в БД.
    """

    result = analyze_email(
        raw_eml
    )

    record = save_email_analysis(
        result=result,
        database=database,
    )

    return result.model_copy(
        update={
            "analysis_id": (
                record.id
            )
        }
    )