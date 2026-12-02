from __future__ import annotations

import hmac
import logging
import time

from types import SimpleNamespace
from threading import Lock

from sqlalchemy import update
from sqlalchemy.orm import Session

from app.analyzers.file.deep_document_nlp_service import (
    analyze_document_with_deep_nlp,
)
from app.analyzers.file.inspector import (
    inspect_file,
)
from app.analyzers.file.ooxml_parser import (
    parse_ooxml_content,
)
from app.analyzers.file.pdf_parser import (
    parse_pdf_content,
)
from app.db.models.analysis import (
    AnalysisJobRecord,
    utc_now,
)
from app.services.analysis_job_service import (
    get_analysis_job,
)
from app.services.deep_document_history_service import (
    save_deep_document_analysis,
)
from app.services.pdf_deep_job_preparation_service import (
    verify_owned_file_fast_source,
)


logger = logging.getLogger(
    "uvicorn.error"
)


_DEEP_INFERENCE_LOCK = Lock()


class DeepJobExecutionError(
    ValueError
):
    pass


def _claim_job(
    *,
    database: Session,
    job_id: str,
) -> bool:

    result = database.execute(
        update(
            AnalysisJobRecord
        )
        .where(
            AnalysisJobRecord.id
            == job_id,

            AnalysisJobRecord.analysis_type
            == "file",

            AnalysisJobRecord.mode
            == "deep",

            AnalysisJobRecord.status
            == "queued",
        )
        .values(
            status="running",

            progress=5,

            current_stage=(
                "Проверяется исходный документ"
            ),
        )
    )

    database.commit()

    return (
        result.rowcount
        == 1
    )


def _set_stage(
    *,
    database: Session,
    job_id: str,
    progress: int,
    stage: str,
) -> None:

    database.execute(
        update(
            AnalysisJobRecord
        )
        .where(
            AnalysisJobRecord.id
            == job_id,

            AnalysisJobRecord.mode
            == "deep",

            AnalysisJobRecord.status
            == "running",
        )
        .values(
            progress=progress,
            current_stage=stage,
        )
    )

    database.commit()


def _fail_job(
    *,
    database: Session,
    job_id: str,
) -> None:

    database.execute(
        update(
            AnalysisJobRecord
        )
        .where(
            AnalysisJobRecord.id
            == job_id,

            AnalysisJobRecord.mode
            == "deep",

            AnalysisJobRecord.status
            == "running",
        )
        .values(
            status="failed",

            progress=100,

            current_stage=(
                "Глубокий анализ "
                "завершился ошибкой"
            ),

            error_message=(
                "Не удалось завершить "
                "глубокий анализ документа."
            ),

            completed_at=(
                utc_now()
            ),
        )
    )

    database.commit()


def _extract_document_text(
    *,
    raw_file: bytes,
    detected_type: str,
):
    """
    Возвращает:
        extracted_text,
        metadata-compatible object.
    """

    if detected_type == "pdf":

        parsed = parse_pdf_content(
            raw_file
        )

        return (
            parsed.extracted_text,
            parsed,
        )

    parsed = parse_ooxml_content(
        raw_file=raw_file,

        document_type=(
            detected_type
        ),
    )

    metadata = SimpleNamespace(
        page_count=0,

        pages_with_text=(
            1
            if parsed.has_extractable_text
            else 0
        ),

        extracted_text_length=(
            parsed.extracted_text_length
        ),

        text_truncated=(
            parsed.text_truncated
        ),

        text_extraction_error_count=0,
    )

    return (
        parsed.extracted_text,
        metadata,
    )


def run_file_deep_job(
    *,
    bind,
    job_id: str,
    raw_file: bytes,
    filename: str,
    source_record_id: str,
) -> str:
    """
    Generic manual/automatic Deep worker
    для PDF / DOCX / XLSX.

    Deep NLP получает только безопасно
    извлечённый текст документа.
    """

    with Session(
        bind=bind
    ) as database:

        if not _claim_job(
            database=database,
            job_id=job_id,
        ):
            return "skipped"

        started = (
            time.perf_counter()
        )

        try:

            job = get_analysis_job(
                database=database,
                job_id=job_id,
            )

            if (
                job is None
                or not job.parent_job_id
            ):
                raise DeepJobExecutionError(
                    "Отсутствует исходное задание."
                )

            parent, source = (
                verify_owned_file_fast_source(
                    database=database,

                    owner_session_id=(
                        job.owner_session_id
                    ),

                    parent_job_id=(
                        job.parent_job_id
                    ),

                    raw_file=(
                        raw_file
                    ),
                )
            )

            if (
                parent.result_record_id
                != source_record_id
                or source.id
                != source_record_id
            ):
                raise DeepJobExecutionError(
                    "Исходная запись изменилась."
                )

            inspection = inspect_file(
                raw_file=raw_file,
                filename=filename,
            )

            if (
                inspection.detected_type
                != source.detected_type
                or not hmac.compare_digest(
                    inspection.sha256.lower(),
                    source.file_sha256.lower(),
                )
            ):
                raise DeepJobExecutionError(
                    "Проверка исходного "
                    "документа не пройдена."
                )

            _set_stage(
                database=database,

                job_id=job_id,

                progress=20,

                stage=(
                    "Безопасно извлекается "
                    "текст документа"
                ),
            )

            (
                extracted_text,
                parsed_metadata,
            ) = _extract_document_text(
                raw_file=raw_file,

                detected_type=(
                    source.detected_type
                ),
            )

            _set_stage(
                database=database,

                job_id=job_id,

                progress=35,

                stage=(
                    "Ожидание ресурса Deep NLP"
                ),
            )

            with _DEEP_INFERENCE_LOCK:

                _set_stage(
                    database=database,

                    job_id=job_id,

                    progress=40,

                    stage=(
                        "Выполняется Deep NLP "
                        "на mDeBERTa"
                    ),
                )

                result = (
                    analyze_document_with_deep_nlp(
                        extracted_text
                    )
                )

            if (
                result.status
                == "available"
                and (
                    result.decision
                    is None
                    or result.risk_score
                    is None
                )
            ):
                raise DeepJobExecutionError(
                    "Deep NLP вернул "
                    "неполный результат."
                )

            _set_stage(
                database=database,

                job_id=job_id,

                progress=90,

                stage=(
                    "Сохраняется Deep-результат"
                ),
            )

            record = (
                save_deep_document_analysis(
                    database=database,

                    job_id=job_id,

                    parent_job_id=(
                        parent.id
                    ),

                    source_record_id=(
                        source.id
                    ),

                    file_sha256=(
                        source.file_sha256
                    ),

                    source_size_bytes=(
                        source.size_bytes
                    ),

                    parsed=(
                        parsed_metadata
                    ),

                    result=result,

                    total_seconds=(
                        time.perf_counter()
                        - started
                    ),
                )
            )

            job = get_analysis_job(
                database=database,
                job_id=job_id,
            )

            if (
                job is None
                or job.status
                != "running"
            ):
                raise DeepJobExecutionError(
                    "Состояние Deep-задания "
                    "изменилось."
                )

            finished = (
                result.status
                in {
                    "available",
                    "empty",
                }
            )

            job.status = (
                "completed"
                if finished
                else "failed"
            )

            job.progress = 100

            job.current_stage = (
                "Глубокий анализ завершён"
                if finished
                else "Deep NLP недоступен"
            )

            job.result_record_id = (
                record.id
            )

            job.result_score = (
                result.risk_score
            )

            job.result_risk_level = None

            job.error_message = (
                None
                if finished
                else (
                    "Не удалось выполнить "
                    "Deep NLP."
                )
            )

            job.completed_at = (
                utc_now()
            )

            database.commit()

            return (
                "completed"
                if finished
                else "failed"
            )

        except Exception as error:

            database.rollback()

            logger.error(
                "Deep document job failed: "
                "job_id=%s error_type=%s",
                job_id,
                type(
                    error
                ).__name__,
            )

            try:

                _fail_job(
                    database=database,
                    job_id=job_id,
                )

            except Exception:

                database.rollback()

                logger.error(
                    "Could not mark Deep "
                    "document job as failed: "
                    "job_id=%s",
                    job_id,
                )

            return "failed"


def run_pdf_deep_job(
    *,
    bind,
    job_id: str,
    raw_pdf: bytes,
    filename: str,
    source_record_id: str,
) -> str:
    """
    Backward-compatible wrapper used
    by the existing automatic PDF flows.
    """

    return run_file_deep_job(
        bind=bind,

        job_id=job_id,

        raw_file=raw_pdf,

        filename=filename,

        source_record_id=(
            source_record_id
        ),
    )
