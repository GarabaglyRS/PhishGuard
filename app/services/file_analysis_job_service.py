from __future__ import annotations

import logging

from sqlalchemy.orm import Session

from app.analyzers.file.inspector import (
    inspect_file,
)
from app.analyzers.file.ooxml_analyzer import (
    analyze_ooxml,
)
from app.analyzers.file.pdf_analyzer import (
    analyze_pdf,
)
from app.services.analysis_job_service import (
    mark_job_completed,
    mark_job_failed,
    mark_job_running,
)
from app.services.file_analysis_history_service import (
    save_ooxml_analysis,
    save_pdf_analysis,
)


logger = logging.getLogger(
    "uvicorn.error"
)


def _run_file_fast_job(
    *,
    bind,
    job_id: str,
    raw_file: bytes,
    filename: str,
) -> None:
    """
    Общий Fast worker для PDF / DOCX / XLSX.

    Исходный файл существует только
    в памяти процесса.
    """

    with Session(
        bind=bind
    ) as database:

        try:

            mark_job_running(
                database=database,
                job_id=job_id,
                progress=10,
                stage=(
                    "Определяется формат документа"
                ),
            )

            inspection = inspect_file(
                raw_file=raw_file,
                filename=filename,
            )

            if (
                inspection.detected_type
                == "pdf"
            ):

                mark_job_running(
                    database=database,
                    job_id=job_id,
                    progress=20,
                    stage=(
                        "Проверяется структура PDF"
                    ),
                )

                result = analyze_pdf(
                    raw_pdf=raw_file,
                    filename=filename,
                )

                save_result = (
                    save_pdf_analysis
                )

            else:

                mark_job_running(
                    database=database,
                    job_id=job_id,
                    progress=20,
                    stage=(
                        "Проверяется структура OOXML"
                    ),
                )

                result = analyze_ooxml(
                    raw_file=raw_file,
                    filename=filename,
                )

                save_result = (
                    save_ooxml_analysis
                )

            mark_job_running(
                database=database,
                job_id=job_id,
                progress=90,
                stage=(
                    "Сохраняется результат"
                ),
            )

            record = save_result(
                result=result,
                database=database,
            )

            mark_job_completed(
                database=database,
                job_id=job_id,

                result_record_id=(
                    record.id
                ),

                result_score=(
                    result.score
                ),

                result_risk_level=(
                    result.risk_level
                ),
            )

        except Exception:

            database.rollback()

            logger.exception(
                "Background file analysis failed"
            )

            try:

                mark_job_failed(
                    database=database,
                    job_id=job_id,

                    public_message=(
                        "Не удалось завершить "
                        "анализ документа."
                    ),
                )

            except Exception:

                logger.exception(
                    "Could not mark file "
                    "analysis job as failed"
                )


def run_file_fast_job(
    *,
    bind,
    job_id: str,
    raw_file: bytes,
    filename: str,
) -> None:

    _run_file_fast_job(
        bind=bind,
        job_id=job_id,
        raw_file=raw_file,
        filename=filename,
    )


def run_pdf_fast_job(
    *,
    bind,
    job_id: str,
    raw_pdf: bytes,
    filename: str,
) -> None:
    """
    Совместимость со старым PDF flow.
    """

    _run_file_fast_job(
        bind=bind,
        job_id=job_id,
        raw_file=raw_pdf,
        filename=filename,
    )


def run_ooxml_fast_job(
    *,
    bind,
    job_id: str,
    raw_file: bytes,
    filename: str,
) -> None:

    _run_file_fast_job(
        bind=bind,
        job_id=job_id,
        raw_file=raw_file,
        filename=filename,
    )
