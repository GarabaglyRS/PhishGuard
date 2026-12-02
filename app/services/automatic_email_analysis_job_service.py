from __future__ import annotations

import logging

from dataclasses import dataclass
from typing import Any

from sqlalchemy.orm import Session

from app.analyzers.email.analyzer import (
    analyze_email,
)
from app.analyzers.email.schemas import (
    EmailAnalysisResult,
)
from app.db.models.analysis import (
    AnalysisJobRecord,
    utc_now,
)
from app.db.models.security_event import (
    SecurityEventRecord,
)
from app.intake.schemas import (
    NormalizedEmailEvent,
)
from app.services.analysis_job_service import (
    create_analysis_job,
    get_analysis_job,
    mark_job_completed,
    mark_job_failed,
    mark_job_running,
)
from app.services.automatic_email_artifact_service import (
    resolve_collector_eml_artifact,
)
from app.services.automatic_email_pdf_attachment_job_service import (
    prepare_automatic_email_pdf_attachment_jobs,
)
from app.services.automatic_email_pdf_deep_service import (
    AutomaticEmailPdfDeepSummary,
    run_automatic_email_pdf_deep_jobs,
)
from app.services.decision_policy_service import (
    evaluate_decision_policy,
)
from app.services.email_analysis_history_service import (
    save_email_analysis,
)


logger = logging.getLogger(
    "uvicorn.error"
)


SYSTEM_AUTOMATION_OWNER_SESSION_ID = (
    "00000000-0000-0000-"
    "0000-000000000001"
)


@dataclass(
    frozen=True
)
class AutomaticEmailJobPreparation:
    job_id: str
    created: bool


def prepare_automatic_email_analysis_job(
    *,
    database: Session,
    security_event: SecurityEventRecord,
    event: NormalizedEmailEvent,
) -> AutomaticEmailJobPreparation:
    """
    Создаёт automatic Email AnalysisJob.

    Повторный event_id не должен
    создавать новый job.
    """

    if (
        security_event.channel
        != "email"
    ):
        raise ValueError(
            "SecurityEvent не является "
            "Email-событием."
        )

    if (
        str(event.event_id)
        != security_event.event_id
    ):
        raise ValueError(
            "event_id не соответствует "
            "SecurityEventRecord."
        )

    if (
        security_event
        .primary_analysis_job_id
        is not None
    ):
        existing_job = get_analysis_job(
            database=database,

            job_id=(
                security_event
                .primary_analysis_job_id
            ),
        )

        if existing_job is None:
            raise RuntimeError(
                "SecurityEvent ссылается "
                "на отсутствующий AnalysisJob."
            )

        return AutomaticEmailJobPreparation(
            job_id=existing_job.id,
            created=False,
        )

    job = create_analysis_job(
        database=database,

        owner_session_id=(
            SYSTEM_AUTOMATION_OWNER_SESSION_ID
        ),

        analysis_type="email",

        mode="automatic",
    )

    security_event.primary_analysis_job_id = (
        job.id
    )

    security_event.processing_status = (
        "queued_fast"
    )

    security_event.routing_status = (
        "not_applicable"
    )

    security_event.routing_risk_score = None

    security_event.error_message = None

    database.commit()

    database.refresh(
        security_event
    )

    return AutomaticEmailJobPreparation(
        job_id=job.id,
        created=True,
    )


def _normalize_risk_level(
    value,
) -> str:
    """
    Поддерживает обычную строку
    и Enum-like risk level.
    """

    return str(
        getattr(
            value,
            "value",
            value,
        )
    )


def _safe_int_attribute(
    source: Any,
    attribute_name: str,
    default: int = 0,
) -> int:
    """
    Безопасно получает числовой
    компонент результата анализа.

    Это важно не только для тестов:
    дополнительный компонент результата
    не должен ломать весь automatic pipeline,
    если он отсутствует или равен None.
    """

    value = getattr(
        source,
        attribute_name,
        default,
    )

    if value is None:
        return default

    try:
        return int(
            value
        )

    except (
        TypeError,
        ValueError,
    ):
        return default


def _has_strong_non_attachment_email_signal(
    result: EmailAnalysisResult,
) -> bool:
    """
    Проверяет сильные сигналы,
    которые относятся к самому письму,
    а не к PDF attachment.

    PDF Deep анализирует только PDF.

    Поэтому PDF Deep = not_phishing
    НЕ может отменить, например:

    - HIGH header risk;
    - HIGH text risk;
    - HIGH URL risk.

    Используем безопасный getattr,
    потому что изолированные unit tests
    могут передавать минимальный fake result.
    """

    header_score = (
        _safe_int_attribute(
            result,
            "header_score",
        )
    )

    text_score = (
        _safe_int_attribute(
            result,
            "text_score",
        )
    )

    url_score = (
        _safe_int_attribute(
            result,
            "url_score",
        )
    )

    return (
        header_score >= 60
        or text_score >= 60
        or url_score >= 60
    )


def _apply_email_decision_policy(
    *,
    security_event: SecurityEventRecord,
    email_result: EmailAnalysisResult,
    deep_summary: AutomaticEmailPdfDeepSummary,
) -> None:
    """
    Decision Policy всего Email Event.

    Учитываются:

    - общий Email Fast;
    - отдельные PDF Fast;
    - сильные не-PDF сигналы письма;
    - сильные PDF structural/URL сигналы;
    - optional PDF Deep.

    Fast и Deep не суммируются.
    """

    fast_scores = [
        int(
            email_result.score
        )
    ]

    fast_scores.extend(
        int(score)
        for score
        in deep_summary.attachment_fast_scores
    )

    decisive_fast_signal = (
        _has_strong_non_attachment_email_signal(
            email_result
        )
        or deep_summary.decisive_fast_signal
    )

    result = evaluate_decision_policy(
        fast_scores=(
            fast_scores
        ),

        decisive_fast_signal=(
            decisive_fast_signal
        ),

        deep_triggered=(
            deep_summary.deep_triggered
        ),

        deep_status=(
            deep_summary.deep_status
        ),

        deep_decision=(
            deep_summary.deep_decision
        ),

        processing_failed=(
            deep_summary.processing_failed
        ),
    )

    security_event.decision = (
        result.decision
    )

    security_event.decision_reasons = (
        result.reasons
    )

    if result.decision is None:
        security_event.evaluated_at = None

    else:
        security_event.evaluated_at = (
            utc_now()
        )


def _apply_email_failure_decision(
    *,
    security_event: SecurityEventRecord,
) -> None:
    """
    Техническая ошибка автоматической
    обработки не считается phishing HIGH.

    Она отправляется в SOC Review.
    """

    result = evaluate_decision_policy(
        fast_scores=[],

        processing_failed=True,
    )

    security_event.decision = (
        result.decision
    )

    security_event.decision_reasons = (
        result.reasons
    )

    security_event.evaluated_at = (
        utc_now()
    )


def run_automatic_email_analysis_job(
    *,
    bind,
    security_event_id: str,
    job_id: str,
    artifact: dict,
) -> None:
    """
    Automatic Email pipeline:

        EML
            ↓
        Email Analyzer
            ↓
        Email Fast
            ↓
        PDF Fast child jobs
            ↓
        Automatic Deep Policy
            ↓
        optional PDF Deep
            ↓
        Decision Policy.

    Raw EML и raw PDF
    в SecurityEvent не сохраняются.
    """

    with Session(
        bind=bind
    ) as database:

        try:

            security_event = database.get(
                SecurityEventRecord,
                security_event_id,
            )

            if security_event is None:
                raise RuntimeError(
                    "SecurityEvent не найден."
                )

            job = database.get(
                AnalysisJobRecord,
                job_id,
            )

            if job is None:
                raise RuntimeError(
                    "AnalysisJob не найден."
                )

            if (
                security_event
                .primary_analysis_job_id
                != job_id
            ):
                raise RuntimeError(
                    "AnalysisJob не связан "
                    "с указанным SecurityEvent."
                )

            # =================================
            # EML ARTIFACT
            # =================================

            mark_job_running(
                database=database,

                job_id=job_id,

                progress=10,

                stage=(
                    "Получается исходный EML"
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

            security_event.processing_status = (
                "analyzing_fast"
            )

            database.commit()

            raw_eml = (
                resolve_collector_eml_artifact(
                    ref=artifact["ref"],

                    expected_sha256=(
                        artifact.get(
                            "sha256"
                        )
                    ),

                    expected_size_bytes=(
                        artifact.get(
                            "size_bytes"
                        )
                    ),
                )
            )

            # =================================
            # EMAIL FAST
            # =================================

            mark_job_running(
                database=database,

                job_id=job_id,

                progress=25,

                stage=(
                    "Выполняется анализ письма"
                ),
            )

            email_result = analyze_email(
                raw_eml
            )

            mark_job_running(
                database=database,

                job_id=job_id,

                progress=80,

                stage=(
                    "Сохраняется Email Fast"
                ),
            )

            email_record = (
                save_email_analysis(
                    result=email_result,
                    database=database,
                )
            )

            email_risk_level = (
                _normalize_risk_level(
                    email_result.risk_level
                )
            )

            mark_job_completed(
                database=database,

                job_id=job_id,

                result_record_id=(
                    email_record.id
                ),

                result_score=(
                    email_result.score
                ),

                result_risk_level=(
                    email_risk_level
                ),
            )

            # =================================
            # EML-DEEP-A
            #
            # Материализуем PDF Fast results,
            # уже рассчитанные Email Analyzer.
            #
            # analyze_pdf второй раз
            # НЕ запускается.
            # =================================

            pdf_attachments = (
                prepare_automatic_email_pdf_attachment_jobs(
                    database=database,

                    email_job_id=job_id,

                    raw_eml=raw_eml,

                    email_result=(
                        email_result
                    ),
                )
            )

            security_event = database.get(
                SecurityEventRecord,
                security_event_id,
            )

            if security_event is None:
                raise RuntimeError(
                    "SecurityEvent не найден "
                    "после Email Fast."
                )

            security_event.fast_risk_score = (
                email_result.score
            )

            security_event.fast_risk_level = (
                email_risk_level
            )

            security_event.processing_status = (
                "fast_completed"
            )

            security_event.error_message = None

            database.commit()

            # =================================
            # EML-DEEP-B/C
            #
            # Каждый PDF независимо:
            #
            # PDF Fast
            #   ->
            # Auto Deep Policy
            #   ->
            # optional Deep.
            # =================================

            deep_summary = (
                run_automatic_email_pdf_deep_jobs(
                    bind=bind,

                    security_event_id=(
                        security_event_id
                    ),

                    attachments=(
                        pdf_attachments
                    ),
                )
            )

            # Deep stage использует отдельные
            # SQLAlchemy Session.
            #
            # Поэтому сбрасываем локальный
            # identity map перед чтением
            # обновлённого SecurityEvent.
            database.expire_all()

            security_event = database.get(
                SecurityEventRecord,
                security_event_id,
            )

            if security_event is None:
                raise RuntimeError(
                    "SecurityEvent не найден "
                    "после PDF Deep."
                )

            # =================================
            # DECISION
            # =================================

            _apply_email_decision_policy(
                security_event=(
                    security_event
                ),

                email_result=(
                    email_result
                ),

                deep_summary=(
                    deep_summary
                ),
            )

            database.commit()

        except Exception:

            database.rollback()

            logger.exception(
                "Automatic EML analysis failed"
            )

            # Если основной Email Fast уже
            # успешно завершён, не меняем
            # его job на failed только из-за
            # ошибки дополнительного Deep.
            try:

                job = database.get(
                    AnalysisJobRecord,
                    job_id,
                )

                if (
                    job is not None
                    and job.status
                    != "completed"
                ):

                    mark_job_failed(
                        database=database,

                        job_id=job_id,

                        public_message=(
                            "Не удалось завершить "
                            "автоматический анализ "
                            "электронного письма."
                        ),
                    )

            except Exception:

                logger.exception(
                    "Could not mark automatic "
                    "EML job as failed"
                )

            try:

                security_event = database.get(
                    SecurityEventRecord,
                    security_event_id,
                )

                if security_event is not None:

                    security_event.processing_status = (
                        "failed"
                    )

                    security_event.error_message = (
                        "Не удалось завершить "
                        "автоматическую обработку "
                        "электронного письма."
                    )

                    _apply_email_failure_decision(
                        security_event=(
                            security_event
                        )
                    )

                    database.commit()

            except Exception:

                database.rollback()

                logger.exception(
                    "Could not mark "
                    "SecurityEvent as failed"
                )