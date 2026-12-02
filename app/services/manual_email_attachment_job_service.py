from __future__ import annotations

import logging

from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.analyzers.email.eml_parser import (
    EmlParsingError,
    parse_eml_attachment_payloads,
)
from app.analyzers.file.inspector import (
    FileInspectionError,
    inspect_file,
)
from app.db.models.analysis import (
    AnalysisJobRecord,
)
from app.services.analysis_job_service import (
    create_analysis_job,
    mark_job_failed,
)
from app.services.file_analysis_job_service import (
    run_file_fast_job,
)
from app.services.pdf_deep_handoff_service import (
    run_file_fast_job_with_handoff,
)


logger = logging.getLogger(
    "uvicorn.error"
)


SUPPORTED_MANUAL_EMAIL_DOCUMENT_TYPES = {
    "pdf",
    "docx",
    "xlsx",
}


@dataclass(
    frozen=True
)
class ManualEmailAttachmentJobResult:
    """
    Privacy-safe технический результат
    materialization одного вложения EML.

    Raw bytes и filename здесь
    не сохраняются в БД.
    """

    job_id: str

    detected_type: str

    file_sha256: str

    size_bytes: int

    status: str


def _load_manual_email_parent(
    *,
    database: Session,
    email_job_id: str,
) -> AnalysisJobRecord:
    """
    Проверяет, что source job действительно
    является ручной Email-проверкой.
    """

    parent = database.get(
        AnalysisJobRecord,
        email_job_id,
    )

    if parent is None:

        raise ValueError(
            "Исходная проверка "
            "электронного письма не найдена."
        )

    if (
        parent.analysis_type
        != "email"
    ):

        raise ValueError(
            "Исходное задание "
            "не является Email-анализом."
        )

    if (
        parent.mode
        not in {
            "standard",
            "fast",
        }
    ):

        raise ValueError(
            "Вложения можно материализовать "
            "только для ручной проверки EML."
        )

    return parent


def run_manual_email_document_jobs(
    *,
    bind,
    email_job_id: str,
    raw_eml: bytes,
) -> list[
    ManualEmailAttachmentJobResult
]:
    """
    Создаёт отдельные manual File Fast jobs
    для поддерживаемых вложений EML:

        PDF
        DOCX
        XLSX

    Иерархия:

        Email manual job
            ↓
        File Fast child job
            ↓
        optional manual Deep job

    Deep здесь НЕ запускается автоматически.

    Пользователь принимает решение
    о запуске Deep самостоятельно.

    Body EML также НЕ получает
    отдельный document Deep:
    он уже анализируется Email/Text pipeline.

    Каждое поддерживаемое вложение
    передаётся через существующий
    generic Fast + in-memory Deep handoff.

    Поэтому после Fast оно уже готово
    к существующему manual Deep API.

    Ошибка одного вложения
    не должна ломать весь Email Analysis.
    """

    try:

        attachments = (
            parse_eml_attachment_payloads(
                raw_eml
            )
        )

    except EmlParsingError:

        logger.exception(
            "Could not parse EML attachments "
            "for manual File jobs"
        )

        return []

    with Session(
        bind=bind
    ) as database:

        try:

            parent = (
                _load_manual_email_parent(
                    database=database,

                    email_job_id=(
                        email_job_id
                    ),
                )
            )

            owner_session_id = (
                parent.owner_session_id
            )

        except Exception:

            logger.exception(
                "Could not load manual "
                "Email parent job"
            )

            return []

    results: list[
        ManualEmailAttachmentJobResult
    ] = []

    for attachment in attachments:

        raw_file = (
            attachment.payload
        )

        if not raw_file:

            continue

        filename = (
            attachment.info.safe_filename
            or "attachment"
        )

        try:

            inspection = inspect_file(
                raw_file=raw_file,

                filename=filename,
            )

        except FileInspectionError:

            # Обычные TXT/JPG/ZIP и прочие
            # неподдерживаемые вложения
            # не являются ошибкой Email Analysis.
            continue

        except ValueError:

            continue

        except Exception:

            logger.exception(
                "Unexpected attachment "
                "inspection failure"
            )

            continue

        detected_type = (
            inspection.detected_type
        )

        if (
            detected_type
            not in
            SUPPORTED_MANUAL_EMAIL_DOCUMENT_TYPES
        ):

            continue

        child_job_id: str | None = None

        try:

            with Session(
                bind=bind
            ) as database:

                parent = (
                    _load_manual_email_parent(
                        database=database,

                        email_job_id=(
                            email_job_id
                        ),
                    )
                )

                child_job = (
                    create_analysis_job(
                        database=database,

                        owner_session_id=(
                            parent.owner_session_id
                        ),

                        analysis_type="file",

                        mode="fast",

                        parent_job_id=(
                            parent.id
                        ),
                    )
                )

                child_job_id = (
                    child_job.id
                )

            # ---------------------------------
            # Важно:
            #
            # Используется тот же generic
            # File Fast + Deep handoff,
            # что и standalone PDF/DOCX/XLSX.
            #
            # Поэтому никакой второй
            # реализации File Analyzer
            # для Email не появляется.
            # ---------------------------------

            run_file_fast_job_with_handoff(
                bind=bind,

                job_id=(
                    child_job_id
                ),

                raw_file=(
                    raw_file
                ),

                filename=(
                    filename
                ),

                fast_runner=(
                    run_file_fast_job
                ),
            )

            with Session(
                bind=bind
            ) as database:

                finished_job = database.get(
                    AnalysisJobRecord,
                    child_job_id,
                )

                status = (
                    finished_job.status

                    if finished_job
                    is not None

                    else "failed"
                )

            results.append(
                ManualEmailAttachmentJobResult(
                    job_id=(
                        child_job_id
                    ),

                    detected_type=(
                        detected_type
                    ),

                    file_sha256=(
                        inspection.sha256
                    ),

                    size_bytes=len(
                        raw_file
                    ),

                    status=(
                        status
                    ),
                )
            )

        except Exception:

            logger.exception(
                "Manual EML attachment "
                "Fast job failed"
            )

            if child_job_id is not None:

                try:

                    with Session(
                        bind=bind
                    ) as database:

                        mark_job_failed(
                            database=database,

                            job_id=(
                                child_job_id
                            ),

                            public_message=(
                                "Не удалось завершить "
                                "анализ вложенного "
                                "документа."
                            ),
                        )

                except Exception:

                    logger.exception(
                        "Could not mark manual "
                        "attachment job as failed"
                    )

            # Ошибка одного attachment
            # не превращает весь Email job
            # в failed.
            continue

    return results