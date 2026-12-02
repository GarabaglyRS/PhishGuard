from __future__ import annotations

import hashlib

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.analyzers.email.eml_parser import (
    parse_eml_attachment_payloads,
)
from app.analyzers.email.schemas import (
    EmailAnalysisResult,
)
from app.db.models.analysis import (
    AnalysisJobRecord,
    FileAnalysisRecord,
)
from app.services.analysis_job_service import (
    create_analysis_job,
    mark_job_completed,
)
from app.services.file_analysis_history_service import (
    save_pdf_analysis,
)


@dataclass(
    frozen=True,
    slots=True,
)
class AutomaticEmailPdfAttachmentJob:
    """
    Один PDF attachment automatic Email.

    raw_pdf существует только в памяти
    текущего background flow.
    """

    attachment_sha256: str
    size_bytes: int

    safe_filename: str
    raw_pdf: bytes

    fast_job_id: str
    fast_record_id: str

    fast_score: int
    fast_risk_level: str

    created: bool


def _normalize_risk_level(
    value,
) -> str:

    return str(
        getattr(
            value,
            "value",
            value,
        )
    )


def _find_existing_pdf_job(
    *,
    database: Session,
    email_job_id: str,
    attachment_sha256: str,
) -> tuple[
    AnalysisJobRecord,
    FileAnalysisRecord,
] | None:
    """
    Ищет уже существующий automatic
    File child job конкретного PDF
    по SHA-256.

    Это обеспечивает идемпотентность.
    """

    statement = (
        select(
            AnalysisJobRecord
        )
        .where(
            AnalysisJobRecord.parent_job_id
            == email_job_id
        )
        .where(
            AnalysisJobRecord.analysis_type
            == "file"
        )
        .where(
            AnalysisJobRecord.mode
            == "automatic"
        )
        .order_by(
            AnalysisJobRecord.created_at
        )
    )

    jobs = (
        database.execute(
            statement
        )
        .scalars()
        .all()
    )

    for job in jobs:

        if not job.result_record_id:
            continue

        source = database.get(
            FileAnalysisRecord,
            job.result_record_id,
        )

        if source is None:
            continue

        if (
            source.file_sha256.lower()
            == attachment_sha256.lower()
        ):
            return (
                job,
                source,
            )

    return None


def prepare_automatic_email_pdf_attachment_jobs(
    *,
    database: Session,
    email_job_id: str,
    raw_eml: bytes,
    email_result: EmailAnalysisResult,
) -> list[
    AutomaticEmailPdfAttachmentJob
]:
    """
    Материализует PDF Fast results,
    уже рассчитанные внутри Email Analyzer,
    в отдельные:

        AnalysisJobRecord
        +
        FileAnalysisRecord.

    analyze_pdf() здесь повторно
    НЕ вызывается.

    Иерархия:

        Email automatic job
            ↓
        PDF automatic Fast job

    Этот PDF Fast job далее сможет
    стать parent для automatic Deep.

    Если Email Analyzer не содержит
    PDF results, функция просто
    возвращает пустой список.
    """

    email_job = database.get(
        AnalysisJobRecord,
        email_job_id,
    )

    if email_job is None:
        raise ValueError(
            "Automatic Email job не найден."
        )

    if (
        email_job.analysis_type != "email"
        or email_job.mode != "automatic"
    ):
        raise ValueError(
            "PDF attachments можно связать "
            "только с automatic Email job."
        )

    # -----------------------------------------
    # ВАЖНО:
    #
    # Старые изолированные unit tests
    # могут передавать минимальный fake result:
    #
    # SimpleNamespace(
    #     score=...,
    #     risk_level=...,
    # )
    #
    # А реальные EmailAnalysisResult всегда
    # содержат pdf_attachment_analyses.
    #
    # Если PDF-анализов нет,
    # EML-DEEP bridge делать нечего.
    # -----------------------------------------

    pdf_attachment_analyses = list(
        getattr(
            email_result,
            "pdf_attachment_analyses",
            None,
        )
        or []
    )

    if not pdf_attachment_analyses:
        return []

    # Разбирать MIME attachments второй раз
    # имеет смысл только тогда,
    # когда Email Analyzer действительно
    # нашёл и проанализировал PDF.
    attachment_payloads = (
        parse_eml_attachment_payloads(
            raw_eml
        )
    )

    pdf_results_by_sha256 = {
        (
            item.inspection
            .sha256
            .lower()
        ): item

        for item
        in pdf_attachment_analyses
    }

    prepared: list[
        AutomaticEmailPdfAttachmentJob
    ] = []

    processed_sha256: set[str] = set()

    for attachment in attachment_payloads:

        if not attachment.payload:
            continue

        attachment_sha256 = (
            attachment
            .info
            .sha256
            .lower()
        )

        pdf_result = (
            pdf_results_by_sha256.get(
                attachment_sha256
            )
        )

        # Это не PDF либо PDF Analyzer
        # не сформировал для него result.
        if pdf_result is None:
            continue

        # Один и тот же бинарный PDF
        # в рамках одного письма
        # не материализуем дважды.
        if (
            attachment_sha256
            in processed_sha256
        ):
            continue

        processed_sha256.add(
            attachment_sha256
        )

        # -------------------------------------
        # Дополнительная integrity verification
        # -------------------------------------

        actual_sha256 = (
            hashlib.sha256(
                attachment.payload
            )
            .hexdigest()
            .lower()
        )

        if (
            actual_sha256
            != attachment_sha256
        ):
            raise RuntimeError(
                "SHA-256 PDF attachment "
                "не совпадает с MIME metadata."
            )

        if (
            pdf_result
            .inspection
            .sha256
            .lower()
            != attachment_sha256
        ):
            raise RuntimeError(
                "PDF Fast result относится "
                "к другому attachment."
            )

        if (
            pdf_result
            .inspection
            .size_bytes
            != len(
                attachment.payload
            )
        ):
            raise RuntimeError(
                "Размер PDF attachment "
                "не совпадает с Fast result."
            )

        # -------------------------------------
        # Проверяем идемпотентность
        # -------------------------------------

        existing = (
            _find_existing_pdf_job(
                database=database,

                email_job_id=(
                    email_job_id
                ),

                attachment_sha256=(
                    attachment_sha256
                ),
            )
        )

        if existing is not None:

            (
                existing_job,
                existing_record,
            ) = existing

            prepared.append(
                AutomaticEmailPdfAttachmentJob(
                    attachment_sha256=(
                        attachment_sha256
                    ),

                    size_bytes=(
                        len(
                            attachment.payload
                        )
                    ),

                    safe_filename=(
                        attachment
                        .info
                        .safe_filename
                    ),

                    raw_pdf=(
                        attachment.payload
                    ),

                    fast_job_id=(
                        existing_job.id
                    ),

                    fast_record_id=(
                        existing_record.id
                    ),

                    fast_score=(
                        existing_record
                        .final_score
                    ),

                    fast_risk_level=(
                        existing_record
                        .risk_level
                    ),

                    created=False,
                )
            )

            continue

        # -------------------------------------
        # Создаём отдельный File child job
        # -------------------------------------

        file_job = create_analysis_job(
            database=database,

            owner_session_id=(
                email_job.owner_session_id
            ),

            analysis_type="file",

            mode="automatic",

            parent_job_id=(
                email_job.id
            ),
        )

        # -------------------------------------
        # PDF уже был проанализирован
        # внутри analyze_email().
        #
        # Повторного analyze_pdf() нет.
        # -------------------------------------

        file_record = save_pdf_analysis(
            result=pdf_result,
            database=database,
        )

        risk_level = (
            _normalize_risk_level(
                pdf_result.risk_level
            )
        )

        mark_job_completed(
            database=database,

            job_id=file_job.id,

            result_record_id=(
                file_record.id
            ),

            result_score=(
                pdf_result.score
            ),

            result_risk_level=(
                risk_level
            ),
        )

        prepared.append(
            AutomaticEmailPdfAttachmentJob(
                attachment_sha256=(
                    attachment_sha256
                ),

                size_bytes=(
                    len(
                        attachment.payload
                    )
                ),

                safe_filename=(
                    attachment
                    .info
                    .safe_filename
                ),

                raw_pdf=(
                    attachment.payload
                ),

                fast_job_id=(
                    file_job.id
                ),

                fast_record_id=(
                    file_record.id
                ),

                fast_score=(
                    pdf_result.score
                ),

                fast_risk_level=(
                    risk_level
                ),

                created=True,
            )
        )

    return prepared