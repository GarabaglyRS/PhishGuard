from __future__ import annotations

from sqlalchemy.orm import Session

from app.analyzers.file.deep_document_schemas import (
    DeepDocumentNlpResult,
)
from app.analyzers.file.pdf_schemas import (
    ParsedPdfContent,
)
from app.db.models.deep_document_analysis import (
    DeepDocumentAnalysisRecord,
)


_ALLOWED_SOURCES = {
    "representative",
    "url_context",
    "suspicious_context",
}


_ALLOWED_LABELS = {
    "Весь документ",
    "Начало",
    "Середина",
    "Конец",
    "Контекст URL",
    "Подозрительный контекст",
}


def save_deep_document_analysis(
    *,
    database: Session,
    job_id: str,
    parent_job_id: str,
    source_record_id: str,
    file_sha256: str,
    source_size_bytes: int,
    parsed: ParsedPdfContent,
    result: DeepDocumentNlpResult,
    total_seconds: float,
) -> DeepDocumentAnalysisRecord:
    """
    Добавляет privacy-safe Deep-результат.

    В БД передаются только разрешённые поля.

    ВАЖНО:
    функция выполняет flush, но не commit.
    Worker сохраняет результат и завершает
    job одной транзакцией.
    """

    fragments = []

    for item in result.fragments:

        if item.source not in _ALLOWED_SOURCES:
            raise ValueError(
                "Неизвестный источник "
                "Deep-фрагмента."
            )

        fragments.append(
            {
                "source": item.source,

                "position_label": (
                    item.position_label
                    if item.position_label in _ALLOWED_LABELS
                    else "Контекст"
                ),

                "start": item.start,

                "end": item.end,

                "phishing_probability": (
                    item.phishing_probability
                ),

                "risk_score": item.risk_score,

                "predicted_phishing": (
                    item.predicted_phishing
                ),
            }
        )

    record = DeepDocumentAnalysisRecord(
        job_id=job_id,

        parent_job_id=parent_job_id,

        source_analysis_type="file",

        source_record_id=source_record_id,

        file_sha256=file_sha256.lower(),

        source_size_bytes=source_size_bytes,

        analyzer_version="deep-document-1.0",

        model_name=result.model_name,

        status=result.status,

        decision=result.decision,

        risk_score=result.risk_score,

        document_phishing_probability=(
            result.phishing_probability
        ),

        strongest_fragment_probability=(
            result.strongest_fragment_probability
        ),

        phishing_threshold=(
            result.phishing_threshold
        ),

        strong_fragment_threshold=(
            result.strong_fragment_threshold
        ),

        aggregation_method=(
            result.aggregation_method
        ),

        supporting_fragment_count=(
            result.supporting_fragment_count
        ),

        strong_fragment_count=(
            result.strong_fragment_count
        ),

        uncertain_fragment_count=(
            result.uncertain_fragment_count
        ),

        candidate_fragment_count=(
            result.candidate_fragment_count
        ),

        selected_fragment_count=(
            result.selected_fragment_count
        ),

        selection_limited=(
            result.selection_limited
        ),

        analysis_limited=(
            parsed.text_truncated
            or parsed.text_extraction_error_count > 0
            or result.selection_limited
            or result.status != "available"
        ),

        page_count=parsed.page_count,

        pages_with_text=parsed.pages_with_text,

        extracted_text_length=(
            parsed.extracted_text_length
        ),

        text_truncated=parsed.text_truncated,

        text_extraction_error_count=(
            parsed.text_extraction_error_count
        ),

        fragment_results=fragments,

        inference_seconds=result.inference_seconds,

        total_seconds=total_seconds,
    )

    database.add(record)

    database.flush()

    return record