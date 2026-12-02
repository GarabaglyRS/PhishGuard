from __future__ import annotations

import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.analyzers.email.eml_parser import (
    parse_eml_attachment_payloads,
)
from app.analyzers.file.inspector import (
    FileInspectionError,
    inspect_file,
)
from app.db.models.analysis import (
    AnalysisJobRecord,
    EmailAnalysisRecord,
    FileAnalysisRecord,
    utc_now,
)
from app.db.models.deep_document_analysis import (
    DeepDocumentAnalysisRecord,
)
from app.db.models.security_event import (
    SecurityEventRecord,
)
from app.services.analysis_job_service import (
    create_analysis_job,
)
from app.services.automatic_deep_policy_service import (
    evaluate_automatic_deep_policy,
)
from app.services.automatic_email_artifact_service import (
    AutomaticEmailArtifactError,
    resolve_collector_eml_artifact,
)
from app.services.automatic_pdf_deep_job_service import (
    prepare_automatic_file_deep_job,
)
from app.services.decision_policy_service import (
    evaluate_decision_policy,
)
from app.services.file_analysis_job_service import (
    run_file_fast_job,
)
from app.services.pdf_deep_job_service import (
    run_file_deep_job,
)


logger = logging.getLogger(
    "uvicorn.error"
)


SYSTEM_AUTOMATION_OWNER_SESSION_ID = (
    "00000000-0000-0000-"
    "0000-000000000001"
)


SUPPORTED_OFFICE_TYPES = {
    "docx",
    "xlsx",
}


def _find_existing_office_job(
    *,
    database: Session,
    email_job_id: str,
    file_sha256: str,
    detected_type: str,
) -> AnalysisJobRecord | None:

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

        if (
            source is not None
            and source.detected_type
            == detected_type
            and source.file_sha256.lower()
            == file_sha256.lower()
        ):
            return job

    return None


def _find_deep_job(
    *,
    database: Session,
    fast_job_id: str,
) -> AnalysisJobRecord | None:

    statement = (
        select(
            AnalysisJobRecord
        )
        .where(
            AnalysisJobRecord.parent_job_id
            == fast_job_id
        )
        .where(
            AnalysisJobRecord.analysis_type
            == "file"
        )
        .where(
            AnalysisJobRecord.mode
            == "deep"
        )
        .order_by(
            AnalysisJobRecord.created_at.desc()
        )
        .limit(1)
    )

    return (
        database.execute(
            statement
        )
        .scalars()
        .first()
    )


def _deep_decision(
    *,
    database: Session,
    deep_job: AnalysisJobRecord,
) -> str | None:

    if not deep_job.result_record_id:
        return None

    result = database.get(
        DeepDocumentAnalysisRecord,
        deep_job.result_record_id,
    )

    if (
        result is None
        or not result.decision
    ):
        return None

    return str(
        result.decision
    ).lower()


def _has_decisive_file_signal(
    source: FileAnalysisRecord,
) -> bool:

    return (
        int(
            source.structural_score
            or 0
        )
        >= 60
        or bool(
            source.has_javascript
        )
        or bool(
            source.has_launch_action
        )
        or int(
            source.url_score
            or 0
        )
        >= 60
    )


def _safe_int(
    source,
    field: str,
) -> int:

    value = getattr(
        source,
        field,
        0,
    )

    if value is None:
        return 0

    try:
        return int(
            value
        )

    except (
        TypeError,
        ValueError,
    ):
        return 0


def _has_strong_email_signal(
    analysis: EmailAnalysisRecord | None,
) -> bool:

    if analysis is None:
        return False

    return any(
        _safe_int(
            analysis,
            field,
        )
        >= 60
        for field in (
            "header_score",
            "text_score",
            "url_score",
        )
    )


def _child_file_jobs(
    *,
    database: Session,
    email_job_id: str,
) -> list[AnalysisJobRecord]:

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

    return list(
        database.execute(
            statement
        )
        .scalars()
        .all()
    )


def _append_deep_reasons(
    *,
    security_event: SecurityEventRecord,
    attachment_index: int,
    detected_type: str,
    policy,
) -> None:

    reasons = list(
        security_event.deep_trigger_reasons
        or []
    )

    existing_codes = {
        str(
            item.get(
                "code",
                "",
            )
        )
        for item in reasons
        if isinstance(
            item,
            dict,
        )
    }

    for reason in policy.reasons:

        base_code = str(
            reason.get(
                "code",
                "deep_policy",
            )
        )

        code = (
            f"{detected_type}_"
            f"attachment_{attachment_index}_"
            f"{base_code}"
        )

        if code in existing_codes:
            continue

        title = str(
            reason.get(
                "title",
                (
                    "Fast-результат требует "
                    "дополнительного анализа"
                ),
            )
        )

        reasons.append(
            {
                "code": code,

                "title": (
                    f"{detected_type.upper()}-"
                    f"вложение #{attachment_index}: "
                    f"{title}"
                ),
            }
        )

        existing_codes.add(
            code
        )

    security_event.deep_trigger_reasons = (
        reasons
    )


def _aggregate_email_decision(
    *,
    database: Session,
    security_event: SecurityEventRecord,
    email_job: AnalysisJobRecord,
) -> None:

    fast_scores: list[int] = []

    if (
        email_job.status
        == "completed"
        and email_job.result_score
        is not None
    ):
        fast_scores.append(
            int(
                email_job.result_score
            )
        )

    email_analysis = None

    if email_job.result_record_id:

        email_analysis = database.get(
            EmailAnalysisRecord,
            email_job.result_record_id,
        )

    decisive_fast_signal = (
        _has_strong_email_signal(
            email_analysis
        )
    )

    file_jobs = _child_file_jobs(
        database=database,
        email_job_id=email_job.id,
    )

    processing_failed = (
        email_job.status
        == "failed"
        or any(
            job.status
            == "failed"
            for job in file_jobs
        )
    )

    deep_jobs: list[
        AnalysisJobRecord
    ] = []

    for file_job in file_jobs:

        if (
            file_job.status
            == "completed"
            and file_job.result_score
            is not None
        ):
            fast_scores.append(
                int(
                    file_job.result_score
                )
            )

        if file_job.result_record_id:

            source = database.get(
                FileAnalysisRecord,
                file_job.result_record_id,
            )

            if source is not None:

                decisive_fast_signal = (
                    decisive_fast_signal
                    or _has_decisive_file_signal(
                        source
                    )
                )

        deep_job = _find_deep_job(
            database=database,
            fast_job_id=file_job.id,
        )

        if deep_job is not None:

            deep_jobs.append(
                deep_job
            )

    deep_triggered = bool(
        deep_jobs
    )

    deep_status = None
    deep_decision = None

    if deep_jobs:

        pending = [
            job
            for job in deep_jobs
            if job.status
            in {
                "queued",
                "running",
            }
        ]

        failed = [
            job
            for job in deep_jobs
            if job.status
            == "failed"
        ]

        completed = [
            job
            for job in deep_jobs
            if job.status
            == "completed"
        ]

        decisions = [
            _deep_decision(
                database=database,
                deep_job=job,
            )
            for job in completed
        ]

        decisions = [
            value
            for value in decisions
            if value
        ]

        if "phishing" in decisions:

            deep_status = "completed"
            deep_decision = "phishing"

        elif pending:

            deep_status = (
                "running"
                if any(
                    job.status
                    == "running"
                    for job in pending
                )
                else "queued"
            )

        elif failed:

            deep_status = "failed"

        elif "uncertain" in decisions:

            deep_status = "completed"
            deep_decision = "uncertain"

        elif (
            decisions
            and all(
                value
                == "not_phishing"
                for value in decisions
            )
        ):

            deep_status = "completed"
            deep_decision = (
                "not_phishing"
            )

        else:

            deep_status = "completed"

    decision = evaluate_decision_policy(
        fast_scores=fast_scores,

        decisive_fast_signal=(
            decisive_fast_signal
        ),

        deep_triggered=(
            deep_triggered
        ),

        deep_status=(
            deep_status
        ),

        deep_decision=(
            deep_decision
        ),

        processing_failed=(
            processing_failed
        ),
    )

    security_event.deep_triggered = (
        deep_triggered
    )

    security_event.decision = (
        decision.decision
    )

    security_event.decision_reasons = (
        decision.reasons
    )

    security_event.evaluated_at = (
        utc_now()
        if decision.decision
        is not None
        else None
    )

    if processing_failed:

        security_event.processing_status = (
            "failed"
        )

        security_event.error_message = (
            "Не удалось завершить анализ "
            "одного из вложенных документов."
        )

    elif deep_triggered:

        if deep_status in {
            "queued",
            "running",
        }:

            security_event.processing_status = (
                "queued_deep"
            )

        elif deep_status == "failed":

            security_event.processing_status = (
                "deep_failed"
            )

        else:

            security_event.processing_status = (
                "deep_completed"
            )

        security_event.error_message = None

    else:

        security_event.processing_status = (
            "fast_completed"
        )

        security_event.error_message = None

def run_automatic_email_office_analysis(
    *,
    bind,
    security_event_id: str,
    email_job_id: str,
    artifact: dict,
) -> None:
    """
    Automatic Email extension
    для DOCX/XLSX-вложений.

    Выполняется после существующего
    Email/PDF pipeline.

    PDF здесь повторно
    не анализируется.
    """

    try:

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

        attachments = (
            parse_eml_attachment_payloads(
                raw_eml
            )
        )

        candidates = []

        for (
            index,
            attachment,
        ) in enumerate(
            attachments,
            start=1,
        ):

            if not attachment.payload:
                continue

            try:

                inspection = inspect_file(
                    raw_file=(
                        attachment.payload
                    ),

                    filename=(
                        attachment
                        .info
                        .safe_filename
                    ),
                )

            except (
                FileInspectionError,
                ValueError,
            ):

                continue

            if (
                inspection.detected_type
                not in SUPPORTED_OFFICE_TYPES
            ):

                continue

            candidates.append(
                (
                    index,
                    attachment,
                    inspection,
                )
            )

        for (
            index,
            attachment,
            inspection,
        ) in candidates:

            with Session(
                bind=bind
            ) as database:

                security_event = (
                    database.get(
                        SecurityEventRecord,
                        security_event_id,
                    )
                )

                email_job = (
                    database.get(
                        AnalysisJobRecord,
                        email_job_id,
                    )
                )

                if (
                    security_event
                    is None

                    or email_job
                    is None
                ):

                    raise RuntimeError(
                        "Email SecurityEvent/"
                        "AnalysisJob не найден."
                    )

                if (
                    email_job.analysis_type
                    != "email"

                    or email_job.mode
                    != "automatic"

                    or email_job.status
                    != "completed"
                ):

                    raise RuntimeError(
                        "DOCX/XLSX pipeline "
                        "ожидает завершённый "
                        "automatic Email job."
                    )

                fast_job = (
                    _find_existing_office_job(
                        database=database,

                        email_job_id=(
                            email_job.id
                        ),

                        file_sha256=(
                            inspection.sha256
                        ),

                        detected_type=(
                            inspection
                            .detected_type
                        ),
                    )
                )

                created = False

                if fast_job is None:

                    fast_job = (
                        create_analysis_job(
                            database=database,

                            owner_session_id=(
                                SYSTEM_AUTOMATION_OWNER_SESSION_ID
                            ),

                            analysis_type=(
                                "file"
                            ),

                            mode=(
                                "automatic"
                            ),

                            parent_job_id=(
                                email_job.id
                            ),
                        )
                    )

                    created = True

                fast_job_id = (
                    fast_job.id
                )

            # =================================
            # FAST DOCX / XLSX
            # =================================

            if created:

                run_file_fast_job(
                    bind=bind,

                    job_id=(
                        fast_job_id
                    ),

                    raw_file=(
                        attachment.payload
                    ),

                    filename=(
                        attachment
                        .info
                        .safe_filename
                    ),
                )

            with Session(
                bind=bind
            ) as database:

                fast_job = (
                    database.get(
                        AnalysisJobRecord,
                        fast_job_id,
                    )
                )

                security_event = (
                    database.get(
                        SecurityEventRecord,
                        security_event_id,
                    )
                )

                if (
                    fast_job is None

                    or security_event
                    is None
                ):

                    continue

                if (
                    fast_job.status
                    != "completed"

                    or not fast_job
                    .result_record_id
                ):

                    continue

                source = database.get(
                    FileAnalysisRecord,

                    fast_job
                    .result_record_id,
                )

                if source is None:
                    continue

                policy = (
                    evaluate_automatic_deep_policy(
                        source
                    )
                )

                # =============================
                # DEEP НЕ НУЖЕН
                # =============================

                if not policy.trigger:
                    continue

                # =============================
                # AUTO DEEP
                # =============================

                _append_deep_reasons(
                    security_event=(
                        security_event
                    ),

                    attachment_index=(
                        index
                    ),

                    detected_type=(
                        source.detected_type
                    ),

                    policy=policy,
                )

                preparation = (
                    prepare_automatic_file_deep_job(
                        database=database,

                        fast_job_id=(
                            fast_job.id
                        ),
                    )
                )

                deep_job_id = (
                    preparation.job_id
                )

                source_record_id = (
                    preparation
                    .source_record_id
                )

                database.commit()

            if preparation.created:

                run_file_deep_job(
                    bind=bind,

                    job_id=(
                        deep_job_id
                    ),

                    raw_file=(
                        attachment.payload
                    ),

                    filename=(
                        attachment
                        .info
                        .safe_filename
                    ),

                    source_record_id=(
                        source_record_id
                    ),
                )

        # =====================================
        # FINAL EMAIL DECISION
        # =====================================

        with Session(
            bind=bind
        ) as database:

            security_event = (
                database.get(
                    SecurityEventRecord,
                    security_event_id,
                )
            )

            email_job = (
                database.get(
                    AnalysisJobRecord,
                    email_job_id,
                )
            )

            if (
                security_event
                is not None

                and email_job
                is not None
            ):

                _aggregate_email_decision(
                    database=database,

                    security_event=(
                        security_event
                    ),

                    email_job=(
                        email_job
                    ),
                )

                database.commit()

    # =========================================
    # ВАЖНО:
    #
    # Source EML относится к основному
    # Automatic Email worker.
    #
    # Если Office extension не смог
    # повторно получить EML, он НЕ должен
    # переводить SecurityEvent в failed.
    # =========================================

    except AutomaticEmailArtifactError as error:

        logger.warning(
            "Automatic Email Office "
            "analysis skipped because "
            "source EML is unavailable: %s",
            str(
                error
            ),
        )

        return

    # =========================================
    # Реальная ошибка Office pipeline.
    # =========================================

    except Exception:

        logger.exception(
            "Automatic Email Office "
            "attachment analysis failed"
        )

        with Session(
            bind=bind
        ) as database:

            security_event = (
                database.get(
                    SecurityEventRecord,
                    security_event_id,
                )
            )

            if security_event is None:
                return

            email_job = (
                database.get(
                    AnalysisJobRecord,
                    email_job_id,
                )
            )

            fast_scores: list[int] = []

            if (
                email_job
                is not None

                and email_job
                .result_score
                is not None
            ):

                fast_scores.append(
                    int(
                        email_job
                        .result_score
                    )
                )

            decision = (
                evaluate_decision_policy(
                    fast_scores=(
                        fast_scores
                    ),

                    processing_failed=True,
                )
            )

            security_event.processing_status = (
                "failed"
            )

            security_event.error_message = (
                "Не удалось завершить "
                "анализ DOCX/XLSX-"
                "вложений Email."
            )

            security_event.decision = (
                decision.decision
            )

            security_event.decision_reasons = (
                decision.reasons
            )

            security_event.evaluated_at = (
                utc_now()
            )

            database.commit()