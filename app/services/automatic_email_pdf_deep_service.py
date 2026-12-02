from __future__ import annotations

import logging

from dataclasses import dataclass
from typing import Any

from sqlalchemy.orm import Session

from app.db.models.analysis import (
    AnalysisJobRecord,
    FileAnalysisRecord,
)
from app.db.models.deep_document_analysis import (
    DeepDocumentAnalysisRecord,
)
from app.db.models.security_event import (
    SecurityEventRecord,
)
from app.services.automatic_deep_policy_service import (
    evaluate_automatic_deep_policy,
)
from app.services.automatic_email_pdf_attachment_job_service import (
    AutomaticEmailPdfAttachmentJob,
)
from app.services.automatic_pdf_deep_job_service import (
    prepare_automatic_pdf_deep_job,
)
from app.services.pdf_deep_job_service import (
    run_pdf_deep_job,
)


logger = logging.getLogger(
    "uvicorn.error"
)


@dataclass(
    frozen=True,
    slots=True,
)
class AutomaticEmailPdfDeepSummary:
    """
    Итог Deep-этапа для всех PDF
    конкретного automatic Email Event.

    Это агрегат для Event/Decision Policy.

    Отдельные Fast и Deep результаты
    по-прежнему хранятся в своих таблицах.
    """

    deep_triggered: bool

    deep_trigger_reasons: list[
        dict[str, Any]
    ]

    deep_status: str | None

    deep_decision: str | None

    decisive_fast_signal: bool

    attachment_fast_scores: list[int]

    deep_job_count: int

    deep_completed_count: int

    deep_failed_count: int

    processing_failed: bool


def _empty_summary() -> AutomaticEmailPdfDeepSummary:

    return AutomaticEmailPdfDeepSummary(
        deep_triggered=False,

        deep_trigger_reasons=[],

        deep_status=None,

        deep_decision=None,

        decisive_fast_signal=False,

        attachment_fast_scores=[],

        deep_job_count=0,

        deep_completed_count=0,

        deep_failed_count=0,

        processing_failed=False,
    )


def _has_decisive_pdf_fast_signal(
    source: FileAnalysisRecord,
) -> bool:
    """
    Сильный независимый PDF Fast signal.

    Такому сигналу Deep не нужен
    для подтверждения.
    """

    structural_score = int(
        source.structural_score
        or 0
    )

    url_score = int(
        source.url_score
        or 0
    )

    return (
        structural_score >= 60
        or bool(
            source.has_javascript
        )
        or bool(
            source.has_launch_action
        )
        or url_score >= 60
    )


def _build_attachment_reason(
    *,
    attachment_index: int,
    reason: dict[str, Any],
) -> dict[str, str]:
    """
    Privacy-safe причина Auto Deep.

    Имя PDF и его содержимое
    здесь не сохраняются.
    """

    base_code = str(
        reason.get(
            "code",
            "deep_policy_recommendation",
        )
    )

    base_title = str(
        reason.get(
            "title",
            (
                "PDF требует дополнительного "
                "содержательного анализа"
            ),
        )
    )

    return {
        "code": (
            f"pdf_attachment_"
            f"{attachment_index}_"
            f"{base_code}"
        ),

        "title": (
            f"PDF-вложение "
            f"#{attachment_index}: "
            f"{base_title}"
        ),
    }


def _load_fast_source(
    *,
    database: Session,
    attachment: AutomaticEmailPdfAttachmentJob,
) -> tuple[
    AnalysisJobRecord,
    FileAnalysisRecord,
]:
    """
    Повторно проверяет связь:

    attachment
        ->
    automatic File Fast job
        ->
    FileAnalysisRecord.
    """

    fast_job = database.get(
        AnalysisJobRecord,
        attachment.fast_job_id,
    )

    if fast_job is None:
        raise RuntimeError(
            "PDF Fast job не найден."
        )

    if (
        fast_job.analysis_type != "file"
        or fast_job.mode != "automatic"
        or fast_job.status != "completed"
        or not fast_job.result_record_id
    ):
        raise RuntimeError(
            "Некорректное состояние "
            "Email PDF Fast job."
        )

    if (
        fast_job.result_record_id
        != attachment.fast_record_id
    ):
        raise RuntimeError(
            "PDF Fast result изменился."
        )

    source = database.get(
        FileAnalysisRecord,
        fast_job.result_record_id,
    )

    if (
        source is None
        or source.detected_type != "pdf"
    ):
        raise RuntimeError(
            "PDF Fast result не найден."
        )

    if (
        source.file_sha256.lower()
        != attachment
        .attachment_sha256
        .lower()
    ):
        raise RuntimeError(
            "SHA-256 PDF Fast result "
            "не совпадает с attachment."
        )

    if (
        source.size_bytes
        != attachment.size_bytes
    ):
        raise RuntimeError(
            "Размер PDF Fast result "
            "не совпадает с attachment."
        )

    return (
        fast_job,
        source,
    )


def _aggregate_deep_state(
    *,
    database: Session,
    deep_job_ids: list[str],
) -> tuple[
    str | None,
    str | None,
    int,
    int,
]:
    """
    Агрегирует несколько attachment Deep jobs
    в состояние Email Event.

    Приоритет решения:

    phishing
        >
    failure
        >
    uncertain
        >
    not_phishing
    """

    if not deep_job_ids:
        return (
            None,
            None,
            0,
            0,
        )

    decisions: list[str] = []

    completed_count = 0
    failed_count = 0
    pending_count = 0

    for deep_job_id in deep_job_ids:

        job = database.get(
            AnalysisJobRecord,
            deep_job_id,
        )

        if job is None:
            failed_count += 1
            continue

        if job.status == "failed":

            failed_count += 1
            continue

        if job.status != "completed":

            pending_count += 1
            continue

        completed_count += 1

        if not job.result_record_id:
            continue

        result = database.get(
            DeepDocumentAnalysisRecord,
            job.result_record_id,
        )

        if (
            result is not None
            and result.decision
        ):
            decisions.append(
                str(
                    result.decision
                ).lower()
            )

    # Deep уже подтвердил phishing.
    #
    # Даже если другой attachment
    # завершился ошибкой, подтверждённый
    # phishing не игнорируется.
    if "phishing" in decisions:

        return (
            "completed",
            "phishing",
            completed_count,
            failed_count,
        )

    if pending_count > 0:

        return (
            "running",
            None,
            completed_count,
            failed_count,
        )

    if failed_count > 0:

        return (
            "failed",
            None,
            completed_count,
            failed_count,
        )

    if "uncertain" in decisions:

        return (
            "completed",
            "uncertain",
            completed_count,
            failed_count,
        )

    if (
        decisions
        and all(
            decision == "not_phishing"
            for decision
            in decisions
        )
    ):

        return (
            "completed",
            "not_phishing",
            completed_count,
            failed_count,
        )

    # completed job без полноценного verdict.
    return (
        "completed",
        None,
        completed_count,
        failed_count,
    )


def run_automatic_email_pdf_deep_jobs(
    *,
    bind,
    security_event_id: str,
    attachments: list[
        AutomaticEmailPdfAttachmentJob
    ],
) -> AutomaticEmailPdfDeepSummary:
    """
    EML-DEEP-B/C.

    Для каждого PDF attachment:

        существующий PDF Fast record
            ->
        Automatic Deep Policy
            ->
        optional Deep child job
            ->
        run_pdf_deep_job()
            ->
        DeepDocumentAnalysisRecord.

    Несколько PDF одного письма
    обрабатываются независимо.

    Raw PDF существует только
    в памяти этого worker flow.
    """

    if not attachments:
        return _empty_summary()

    trigger_reasons: list[
        dict[str, Any]
    ] = []

    attachment_fast_scores: list[int] = []

    deep_job_ids: list[str] = []

    decisive_fast_signal = False

    deep_triggered = False

    try:

        for (
            attachment_index,
            attachment,
        ) in enumerate(
            attachments,
            start=1,
        ):

            preparation = None

            with Session(
                bind=bind
            ) as database:

                security_event = database.get(
                    SecurityEventRecord,
                    security_event_id,
                )

                if security_event is None:
                    raise RuntimeError(
                        "SecurityEvent не найден."
                    )

                (
                    fast_job,
                    source,
                ) = _load_fast_source(
                    database=database,
                    attachment=attachment,
                )

                attachment_fast_scores.append(
                    int(
                        source.final_score
                    )
                )

                if (
                    _has_decisive_pdf_fast_signal(
                        source
                    )
                ):
                    decisive_fast_signal = True

                policy = (
                    evaluate_automatic_deep_policy(
                        source
                    )
                )

                if not policy.trigger:
                    continue

                deep_triggered = True

                for reason in policy.reasons:

                    trigger_reasons.append(
                        _build_attachment_reason(
                            attachment_index=(
                                attachment_index
                            ),

                            reason=reason,
                        )
                    )

                preparation = (
                    prepare_automatic_pdf_deep_job(
                        database=database,

                        fast_job_id=(
                            fast_job.id
                        ),
                    )
                )

                deep_job_ids.append(
                    preparation.job_id
                )

                security_event.deep_triggered = True

                security_event.deep_trigger_reasons = (
                    trigger_reasons
                )

                security_event.processing_status = (
                    "queued_deep"
                )

                security_event.error_message = None

                database.commit()

            # ---------------------------------
            # Deep inference выполняем
            # вне Session подготовки.
            # ---------------------------------

            if (
                preparation is not None
                and preparation.created
            ):

                run_pdf_deep_job(
                    bind=bind,

                    job_id=(
                        preparation.job_id
                    ),

                    raw_pdf=(
                        attachment.raw_pdf
                    ),

                    filename=(
                        attachment.safe_filename
                    ),

                    source_record_id=(
                        preparation.source_record_id
                    ),
                )

        # =====================================
        # Ни одному PDF Deep не понадобился
        # =====================================

        if not deep_triggered:

            with Session(
                bind=bind
            ) as database:

                security_event = database.get(
                    SecurityEventRecord,
                    security_event_id,
                )

                if security_event is not None:

                    security_event.deep_triggered = (
                        False
                    )

                    security_event.deep_trigger_reasons = (
                        []
                    )

                    database.commit()

            return AutomaticEmailPdfDeepSummary(
                deep_triggered=False,

                deep_trigger_reasons=[],

                deep_status=None,

                deep_decision=None,

                decisive_fast_signal=(
                    decisive_fast_signal
                ),

                attachment_fast_scores=(
                    attachment_fast_scores
                ),

                deep_job_count=0,

                deep_completed_count=0,

                deep_failed_count=0,

                processing_failed=False,
            )

        # =====================================
        # Собираем результаты всех Deep jobs
        # =====================================

        with Session(
            bind=bind
        ) as database:

            (
                deep_status,
                deep_decision,
                completed_count,
                failed_count,
            ) = _aggregate_deep_state(
                database=database,

                deep_job_ids=(
                    deep_job_ids
                ),
            )

            security_event = database.get(
                SecurityEventRecord,
                security_event_id,
            )

            if security_event is None:
                raise RuntimeError(
                    "SecurityEvent не найден."
                )

            security_event.deep_triggered = True

            security_event.deep_trigger_reasons = (
                trigger_reasons
            )

            if failed_count > 0:

                security_event.processing_status = (
                    "deep_failed"
                )

                security_event.error_message = (
                    "Не удалось завершить "
                    "Deep Analysis одного или "
                    "нескольких PDF-вложений."
                )

            elif deep_status == "running":

                security_event.processing_status = (
                    "queued_deep"
                )

            else:

                security_event.processing_status = (
                    "deep_completed"
                )

                security_event.error_message = None

            database.commit()

        return AutomaticEmailPdfDeepSummary(
            deep_triggered=True,

            deep_trigger_reasons=(
                trigger_reasons
            ),

            deep_status=(
                deep_status
            ),

            deep_decision=(
                deep_decision
            ),

            decisive_fast_signal=(
                decisive_fast_signal
            ),

            attachment_fast_scores=(
                attachment_fast_scores
            ),

            deep_job_count=len(
                deep_job_ids
            ),

            deep_completed_count=(
                completed_count
            ),

            deep_failed_count=(
                failed_count
            ),

            processing_failed=False,
        )

    except Exception as error:

        logger.error(
            "Automatic Email PDF Deep stage failed: "
            "event_id=%s error_type=%s",
            security_event_id,
            type(error).__name__,
        )

        failure_reason = {
            "code": (
                "email_pdf_deep_processing_error"
            ),

            "title": (
                "Не удалось завершить "
                "автоматический Deep-этап "
                "PDF-вложения"
            ),
        }

        if (
            failure_reason
            not in trigger_reasons
        ):
            trigger_reasons.append(
                failure_reason
            )

        try:

            with Session(
                bind=bind
            ) as database:

                security_event = database.get(
                    SecurityEventRecord,
                    security_event_id,
                )

                if security_event is not None:

                    security_event.deep_triggered = (
                        deep_triggered
                    )

                    security_event.deep_trigger_reasons = (
                        trigger_reasons
                    )

                    security_event.processing_status = (
                        "deep_failed"
                    )

                    security_event.error_message = (
                        "Не удалось завершить "
                        "автоматический Deep Analysis "
                        "PDF-вложения."
                    )

                    database.commit()

        except Exception:

            logger.error(
                "Could not persist Email "
                "PDF Deep failure: event_id=%s",
                security_event_id,
            )

        return AutomaticEmailPdfDeepSummary(
            deep_triggered=(
                deep_triggered
            ),

            deep_trigger_reasons=(
                trigger_reasons
            ),

            deep_status="failed",

            deep_decision=None,

            decisive_fast_signal=(
                decisive_fast_signal
            ),

            attachment_fast_scores=(
                attachment_fast_scores
            ),

            deep_job_count=len(
                deep_job_ids
            ),

            deep_completed_count=0,

            deep_failed_count=max(
                1,
                len(
                    deep_job_ids
                ),
            ),

            processing_failed=True,
        )