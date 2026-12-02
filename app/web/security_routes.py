from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any, Literal

from fastapi import (
    APIRouter,
    Depends,
    Request,
)
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import (
    func,
    select,
)
from sqlalchemy.orm import Session

from app.db.models.analysis import (
    AnalysisJobRecord,
    EmailAnalysisRecord,
    FileAnalysisRecord,
)
from app.db.models.deep_document_analysis import (
    DeepDocumentAnalysisRecord,
)
from app.db.models.security_event import (
    SecurityEventRecord,
)
from app.db.session import get_db


APP_DIR = (
    Path(__file__)
    .resolve()
    .parents[1]
)


templates = Jinja2Templates(
    directory=str(
        APP_DIR / "templates"
    )
)


router = APIRouter(
    tags=[
        "Security / SOC интерфейс"
    ],
)


SecurityChannelFilter = Literal[
    "all",
    "email",
    "corporate_messenger",
]


PROCESSING_STATUS_LABELS = {
    "received": "Получено",
    "routed": "Маршрутизация выполнена",
    "queued_fast": "Fast-анализ в очереди",
    "analyzing_fast": "Выполняется Fast-анализ",
    "fast_completed": "Fast-анализ завершён",
    "queued_deep": "Deep-анализ в очереди",
    "deep_completed": "Deep-анализ завершён",
    "deep_failed": "Ошибка Deep-анализа",
    "failed": "Ошибка обработки",
}


ROUTING_STATUS_LABELS = {
    "not_evaluated": "Не оценено",
    "not_applicable": "Не применяется",
    "filtered": "Полный анализ не требуется",
    "analysis_required": "Требуется полный анализ",
}


DECISION_LABELS = {
    "allowed": "Эскалация не требуется",
    "soc_review": "Требуется проверка SOC",
    "action_required": "Требуется защитное реагирование",
}


DECISION_DETAILS = {
    "allowed": (
        "Автоматический анализ завершён без "
        "оснований для дополнительной эскалации"
    ),

    "soc_review": (
        "Событие необходимо рассмотреть "
        "специалисту по информационной безопасности"
    ),

    "action_required": (
        "Обнаружены признаки, требующие "
        "защитного реагирования"
    ),
}


def _format_event_time(
    value: datetime | None,
) -> str:

    if value is None:
        return "—"

    if (
        value.tzinfo is not None
        and value.utcoffset() is not None
    ):
        return value.isoformat(
            timespec="minutes"
        )

    return (
        value.strftime(
            "%d.%m.%Y %H:%M"
        )
        + " (время БД)"
    )


def _safe_routing_reasons(
    value,
) -> list[dict[str, Any]]:

    if not isinstance(
        value,
        list,
    ):
        return []

    safe_reasons: list[
        dict[str, Any]
    ] = []

    for item in value:

        if not isinstance(
            item,
            dict,
        ):
            continue

        safe_reasons.append(
            {
                "code": str(
                    item.get(
                        "code",
                        "",
                    )
                ),

                "category": str(
                    item.get(
                        "category",
                        "",
                    )
                ),

                "title": str(
                    item.get(
                        "title",
                        "",
                    )
                ),

                "score": int(
                    item.get(
                        "score",
                        0,
                    )
                ),
            }
        )

    return safe_reasons


def _safe_deep_trigger_reasons(
    value,
) -> list[dict[str, str]]:

    if not isinstance(
        value,
        list,
    ):
        return []

    safe_reasons: list[
        dict[str, str]
    ] = []

    for item in value:

        if not isinstance(
            item,
            dict,
        ):
            continue

        code = str(
            item.get(
                "code",
                "",
            )
        )

        title = str(
            item.get(
                "title",
                "",
            )
        )

        if not code and not title:
            continue

        safe_reasons.append(
            {
                "code": code,
                "title": title,
            }
        )

    return safe_reasons


def _safe_decision_reasons(
    value,
) -> list[dict[str, str]]:

    if not isinstance(
        value,
        list,
    ):
        return []

    safe_reasons: list[
        dict[str, str]
    ] = []

    for item in value:

        if not isinstance(
            item,
            dict,
        ):
            continue

        code = str(
            item.get(
                "code",
                "",
            )
        )

        title = str(
            item.get(
                "title",
                "",
            )
        )

        if not code and not title:
            continue

        safe_reasons.append(
            {
                "code": code,
                "title": title,
            }
        )

    return safe_reasons


def _format_probability_percent(
    value: float | None,
) -> float | None:

    if value is None:
        return None

    return round(
        float(value) * 100,
        2,
    )


def _build_job_view(
    job: AnalysisJobRecord | None,
) -> dict[str, Any] | None:

    if job is None:
        return None

    return {
        "id": job.id,
        "analysis_type": job.analysis_type,
        "mode": job.mode,
        "status": job.status,
        "score": job.result_score,
        "risk_level": job.result_risk_level,
        "result_record_id": job.result_record_id,
        "error_message": job.error_message,
    }


def _find_pdf_deep_job(
    *,
    database: Session,
    pdf_job: AnalysisJobRecord | None,
) -> AnalysisJobRecord | None:

    if pdf_job is None:
        return None

    statement = (
        select(
            AnalysisJobRecord
        )
        .where(
            AnalysisJobRecord.parent_job_id
            == pdf_job.id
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
    )

    return (
        database.execute(
            statement
        )
        .scalars()
        .first()
    )


def _build_deep_analysis_view(
    *,
    database: Session,
    deep_job: AnalysisJobRecord | None,
) -> dict[str, Any] | None:

    if (
        deep_job is None
        or deep_job.result_record_id is None
    ):
        return None

    result = database.get(
        DeepDocumentAnalysisRecord,
        deep_job.result_record_id,
    )

    if result is None:
        return None

    return {
        "id": result.id,
        "status": result.status,
        "decision": result.decision,
        "risk_score": result.risk_score,

        "document_phishing_percent": (
            _format_probability_percent(
                result.document_phishing_probability
            )
        ),

        "strongest_fragment_percent": (
            _format_probability_percent(
                result.strongest_fragment_probability
            )
        ),

        "model_name": result.model_name,

        "candidate_fragment_count": (
            result.candidate_fragment_count
        ),

        "selected_fragment_count": (
            result.selected_fragment_count
        ),

        "supporting_fragment_count": (
            result.supporting_fragment_count
        ),

        "strong_fragment_count": (
            result.strong_fragment_count
        ),

        "uncertain_fragment_count": (
            result.uncertain_fragment_count
        ),

        "analysis_limited": result.analysis_limited,
        "selection_limited": result.selection_limited,

        "inference_seconds": round(
            float(
                result.inference_seconds
                or 0
            ),
            2,
        ),

        "total_seconds": round(
            float(
                result.total_seconds
                or 0
            ),
            2,
        ),
    }


def _find_email_pdf_jobs_by_sha256(
    *,
    database: Session,
    record: SecurityEventRecord,
) -> dict[str, dict[str, Any]]:
    """
    Старое имя функции сохраняем
    ради backward compatibility.

    В реальном SQLAlchemy Session
    mapping включает child File jobs:

        PDF
        DOCX
        XLSX

    Старые unit tests используют
    lightweight FakeDatabase, который
    поддерживает только get().

    В таком случае child-job enrichment
    просто пропускается, а UI продолжает
    использовать privacy-safe данные из
    EmailAnalysisRecord.attachment_results.
    """

    if (
        record.channel != "email"
        or record.primary_analysis_job_id
        is None
    ):
        return {}

    # -----------------------------------------
    # BACKWARD-COMPATIBLE FALLBACK
    # -----------------------------------------
    #
    # Старые frontend unit tests передают
    # FakeDatabase без execute().
    #
    # Это допустимо:
    # attachment_results уже содержит
    # privacy-safe Fast breakdown,
    # поэтому отсутствие child-job query
    # не должно ломать построение view.
    # -----------------------------------------

    execute = getattr(
        database,
        "execute",
        None,
    )

    if not callable(
        execute
    ):
        return {}

    statement = (
        select(
            AnalysisJobRecord
        )
        .where(
            AnalysisJobRecord.parent_job_id
            == record.primary_analysis_job_id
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

    file_jobs = (
        execute(
            statement
        )
        .scalars()
        .all()
    )

    result: dict[
        str,
        dict[str, Any],
    ] = {}

    for file_job in file_jobs:

        if not file_job.result_record_id:
            continue

        source = database.get(
            FileAnalysisRecord,
            file_job.result_record_id,
        )

        if (
            source is None

            or source.detected_type
            not in {
                "pdf",
                "docx",
                "xlsx",
            }

            or not source.file_sha256
        ):
            continue

        deep_job = (
            _find_pdf_deep_job(
                database=database,

                pdf_job=(
                    file_job
                ),
            )
        )

        result[
            source.file_sha256.lower()
        ] = {
            "fast_job": (
                file_job
            ),

            "source": (
                source
            ),

            "deep_job": (
                deep_job
            ),

            "deep_analysis": (
                _build_deep_analysis_view(
                    database=database,

                    deep_job=(
                        deep_job
                    ),
                )
            ),
        }

    return result

def _build_safe_email_attachment_view(
    *,
    index: int,
    item: dict,
    pdf_jobs_by_sha256: dict[
        str,
        dict[str, Any],
    ],
) -> dict[str, Any]:
    """
    Privacy-safe представление
    PDF/DOCX/XLSX attachment.

    pdf_jobs_by_sha256 — старое имя
    аргумента, mapping уже generic.
    """

    extension = str(
        item.get(
            "extension"
        )
        or "unknown"
    ).lower()

    sha256 = str(
        item.get(
            "sha256"
        )
        or ""
    )

    job_info = (
        pdf_jobs_by_sha256.get(
            sha256.lower()
        )
        if sha256
        else None
    )

    fast_job = (
        job_info.get(
            "fast_job"
        )
        if job_info
        else None
    )

    source = (
        job_info.get(
            "source"
        )
        if job_info
        else None
    )

    deep_job = (
        job_info.get(
            "deep_job"
        )
        if job_info
        else None
    )

    deep_analysis = (
        job_info.get(
            "deep_analysis"
        )
        if job_info
        else None
    )

    stored_pdf_analysis = (
        item.get(
            "pdf_analysis"
        )
    )

    safe_pdf_analysis = None

    if isinstance(
        stored_pdf_analysis,
        dict,
    ):

        safe_pdf_analysis = {
            "score": (
                stored_pdf_analysis.get(
                    "score"
                )
            ),

            "risk_level": (
                stored_pdf_analysis.get(
                    "risk_level"
                )
            ),

            "structural_score": (
                stored_pdf_analysis.get(
                    "structural_score"
                )
            ),

            "text_score": (
                stored_pdf_analysis.get(
                    "text_score"
                )
            ),

            "url_score": (
                stored_pdf_analysis.get(
                    "url_score"
                )
            ),

            "page_count": (
                stored_pdf_analysis.get(
                    "page_count"
                )
            ),

            "analysis_limited": (
                stored_pdf_analysis.get(
                    "analysis_limited"
                )
            ),

            "has_javascript": (
                stored_pdf_analysis.get(
                    "has_javascript"
                )
            ),

            "has_launch_action": (
                stored_pdf_analysis.get(
                    "has_launch_action"
                )
            ),

            "embedded_file_count": (
                stored_pdf_analysis.get(
                    "embedded_file_count"
                )
            ),

            "url_count": (
                stored_pdf_analysis.get(
                    "url_count"
                )
            ),
        }

    file_analysis = None
    document_type = None

    if source is not None:

        document_type = str(
            source.detected_type
            or ""
        ).lower()

        file_analysis = {
            "score": (
                source.final_score
            ),

            "risk_level": (
                source.risk_level
            ),

            "structural_score": (
                source.structural_score
            ),

            "text_score": (
                source.text_score
            ),

            "url_score": (
                source.url_score
            ),

            "page_count": (
                source.page_count
            ),

            "analysis_limited": (
                source.analysis_limited
            ),

            "has_javascript": (
                source.has_javascript
            ),

            "has_launch_action": (
                source.has_launch_action
            ),

            "embedded_file_count": (
                source.embedded_file_count
            ),

            "url_count": (
                source.url_count
            ),
        }

    elif safe_pdf_analysis is not None:

        document_type = "pdf"

        file_analysis = dict(
            safe_pdf_analysis
        )

    elif extension in {
        "pdf",
        "docx",
        "xlsx",
    }:

        document_type = extension

    return {
        "index": index,
        "extension": extension,

        "content_type": str(
            item.get(
                "content_type"
            )
            or "unknown"
        ),

        "size_bytes": (
            item.get(
                "size_bytes"
            )
        ),

        "sha256": sha256,

        # Старый contract.
        "is_pdf": (
            document_type
            == "pdf"
        ),

        "pdf_analysis": (
            safe_pdf_analysis
        ),

        # Новый generic contract.
        "is_document": (
            document_type
            in {
                "pdf",
                "docx",
                "xlsx",
            }
        ),

        "document_type": (
            document_type
        ),

        "file_analysis": (
            file_analysis
        ),

        "fast_job": (
            _build_job_view(
                fast_job
            )
        ),

        "deep_job": (
            _build_job_view(
                deep_job
            )
        ),

        "deep_analysis": (
            deep_analysis
        ),
    }

def _build_email_analysis_view(
    *,
    database: Session,
    record: SecurityEventRecord,
) -> dict[str, Any] | None:
    """
    Формирует privacy-safe представление
    automatic Email analysis.

    Поддерживает attachments:

        PDF
        DOCX
        XLSX
        metadata-only files

    Счётчики всегда вычисляются,
    даже если attachments отсутствуют.
    """

    if (
        record.channel != "email"
        or record.primary_analysis_job_id
        is None
    ):
        return None

    job = database.get(
        AnalysisJobRecord,
        record.primary_analysis_job_id,
    )

    if (
        job is None
        or job.analysis_type != "email"
        or job.result_record_id is None
    ):
        return None

    analysis = database.get(
        EmailAnalysisRecord,
        job.result_record_id,
    )

    if analysis is None:
        return None

    # Старое имя helper сохраняется,
    # но внутри mapping уже generic:
    # PDF / DOCX / XLSX.
    pdf_jobs_by_sha256 = (
        _find_email_pdf_jobs_by_sha256(
            database=database,
            record=record,
        )
    )

    raw_attachment_results = (
        analysis.attachment_results

        if isinstance(
            analysis.attachment_results,
            list,
        )

        else []
    )

    attachments: list[
        dict[str, Any]
    ] = []

    for index, item in enumerate(
        raw_attachment_results,
        start=1,
    ):

        if not isinstance(
            item,
            dict,
        ):
            continue

        attachments.append(
            _build_safe_email_attachment_view(
                index=index,
                item=item,

                pdf_jobs_by_sha256=(
                    pdf_jobs_by_sha256
                ),
            )
        )

    # =========================================
    # COUNTERS
    #
    # Все счётчики определяются безусловно.
    # Поэтому даже Email без attachments
    # корректно отдаёт нули.
    # =========================================

    pdf_count = sum(
        1
        for attachment in attachments
        if (
            attachment.get(
                "document_type"
            )
            == "pdf"
        )
    )

    office_count = sum(
        1
        for attachment in attachments
        if (
            attachment.get(
                "document_type"
            )
            in {
                "docx",
                "xlsx",
            }
        )
    )

    document_count = sum(
        1
        for attachment in attachments
        if attachment.get(
            "is_document",
            False,
        )
    )

    non_document_count = (
        len(
            attachments
        )
        - document_count
    )

    # Старый показатель сохраняем,
    # потому что существующие tests/UI
    # могут ещё его использовать.
    non_pdf_count = (
        len(
            attachments
        )
        - pdf_count
    )

    # =========================================
    # DEEP COUNTERS
    # =========================================

    deep_triggered_count = sum(
        1
        for attachment in attachments
        if (
            attachment.get(
                "deep_job"
            )
            is not None
        )
    )

    deep_completed_count = sum(
        1
        for attachment in attachments
        if (
            attachment.get(
                "deep_job"
            )
            is not None

            and attachment[
                "deep_job"
            ].get(
                "status"
            )
            == "completed"
        )
    )

    deep_failed_count = sum(
        1
        for attachment in attachments
        if (
            attachment.get(
                "deep_job"
            )
            is not None

            and attachment[
                "deep_job"
            ].get(
                "status"
            )
            == "failed"
        )
    )

    return {
        "analysis_id": (
            analysis.id
        ),

        "attachment_count": (
            analysis.attachment_count
        ),

        "attachment_score": (
            analysis.attachment_score
        ),

        # -------------------------------------
        # Document breakdown
        # -------------------------------------

        "pdf_count": (
            pdf_count
        ),

        "office_count": (
            office_count
        ),

        "document_count": (
            document_count
        ),

        "non_document_count": (
            non_document_count
        ),

        # Backward compatibility.
        "non_pdf_count": (
            non_pdf_count
        ),

        # -------------------------------------
        # Deep breakdown
        # -------------------------------------

        "deep_triggered_count": (
            deep_triggered_count
        ),

        "deep_completed_count": (
            deep_completed_count
        ),

        "deep_failed_count": (
            deep_failed_count
        ),

        # -------------------------------------
        # Privacy-safe attachment cards
        # -------------------------------------

        "attachments": (
            attachments
        ),
    }

def _find_messenger_pdf_job(
    *,
    database: Session,
    record: SecurityEventRecord,
) -> AnalysisJobRecord | None:

    if (
        record.channel
        != "corporate_messenger"
        or record.artifact_count <= 0
        or record.primary_analysis_job_id
        is None
    ):
        return None

    primary_job = database.get(
        AnalysisJobRecord,
        record.primary_analysis_job_id,
    )

    if primary_job is None:
        return None

    if (
        primary_job.analysis_type
        == "file"
        and primary_job.mode
        == "automatic"
    ):
        return primary_job

    statement = (
        select(
            AnalysisJobRecord
        )
        .where(
            AnalysisJobRecord.parent_job_id
            == primary_job.id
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
            AnalysisJobRecord.created_at.desc()
        )
    )

    return (
        database.execute(
            statement
        )
        .scalars()
        .first()
    )


def _build_event_view(
    *,
    database: Session,
    record: SecurityEventRecord,
) -> dict[str, Any]:

    if record.channel == "email":

        channel_label = "Email"
        channel_code = "email"

    else:

        channel_label = (
            "Corporate Messenger"
        )

        channel_code = "messenger"

    fast_risk_level = (
        record.fast_risk_level.lower()
        if record.fast_risk_level
        else None
    )

    pdf_job = (
        _find_messenger_pdf_job(
            database=database,
            record=record,
        )
    )

    deep_job = (
        _find_pdf_deep_job(
            database=database,
            pdf_job=pdf_job,
        )
    )

    deep_analysis = (
        _build_deep_analysis_view(
            database=database,
            deep_job=deep_job,
        )
    )

    email_analysis = (
        _build_email_analysis_view(
            database=database,
            record=record,
        )
    )

    decision = (
        record.decision
    )

    return {
        "id": record.id,
        "event_id": record.event_id,
        "channel": record.channel,
        "channel_label": channel_label,
        "channel_code": channel_code,
        "source_system": record.source_system,

        "processing_status": (
            record.processing_status
        ),

        "processing_status_label": (
            PROCESSING_STATUS_LABELS.get(
                record.processing_status,
                record.processing_status,
            )
        ),

        "routing_status": (
            record.routing_status
        ),

        "routing_status_label": (
            ROUTING_STATUS_LABELS.get(
                record.routing_status,
                record.routing_status,
            )
        ),

        "routing_risk_score": (
            record.routing_risk_score
        ),

        "routing_reasons": (
            _safe_routing_reasons(
                record.routing_reasons
            )
        ),

        "fast_risk_score": (
            record.fast_risk_score
        ),

        "fast_risk_level": (
            fast_risk_level
        ),

        "artifact_count": (
            record.artifact_count
        ),

        "pdf_job": (
            _build_job_view(
                pdf_job
            )
        ),

        "email_analysis": (
            email_analysis
        ),

        "primary_analysis_job_id": (
            record.primary_analysis_job_id
        ),

        "deep_triggered": (
            record.deep_triggered
        ),

        "deep_trigger_reasons": (
            _safe_deep_trigger_reasons(
                record.deep_trigger_reasons
            )
        ),

        "deep_job": (
            _build_job_view(
                deep_job
            )
        ),

        "deep_analysis": (
            deep_analysis
        ),

        "decision": decision,

        "decision_label": (
            DECISION_LABELS.get(
                decision,
                decision,
            )
            if decision
            else None
        ),

        "decision_detail": (
            DECISION_DETAILS.get(
                decision
            )
            if decision
            else None
        ),

        "decision_reasons": (
            _safe_decision_reasons(
                record.decision_reasons
            )
        ),

        "evaluated_at": (
            _format_event_time(
                record.evaluated_at
            )
            if record.evaluated_at
            else None
        ),

        "error_message": (
            record.error_message
        ),

        "occurred_at": (
            _format_event_time(
                record.occurred_at
            )
        ),

        "created_at": (
            _format_event_time(
                record.created_at
            )
        ),
    }


def _count_events(
    *,
    database: Session,
    channel: str | None = None,
    routing_status: str | None = None,
) -> int:

    statement = (
        select(
            func.count()
        )
        .select_from(
            SecurityEventRecord
        )
    )

    if channel is not None:

        statement = (
            statement.where(
                SecurityEventRecord.channel
                == channel
            )
        )

    if routing_status is not None:

        statement = (
            statement.where(
                SecurityEventRecord.routing_status
                == routing_status
            )
        )

    return int(
        database.scalar(
            statement
        )
        or 0
    )


@router.get(
    "/security/events",
    response_class=HTMLResponse,
    summary=(
        "Журнал автоматических "
        "Security Events"
    ),
)
def security_events_page(
    request: Request,

    channel: SecurityChannelFilter = "all",

    database: Session = Depends(
        get_db
    ),
) -> HTMLResponse:

    statement = (
        select(
            SecurityEventRecord
        )
        .order_by(
            SecurityEventRecord
            .created_at
            .desc()
        )
        .limit(100)
    )

    if channel != "all":

        statement = (
            statement.where(
                SecurityEventRecord.channel
                == channel
            )
        )

    records = (
        database.execute(
            statement
        )
        .scalars()
        .all()
    )

    events = [
        _build_event_view(
            database=database,
            record=record,
        )
        for record
        in records
    ]

    stats = {
        "all": _count_events(
            database=database
        ),

        "email": _count_events(
            database=database,
            channel="email",
        ),

        "messenger": _count_events(
            database=database,
            channel=(
                "corporate_messenger"
            ),
        ),

        "analysis_required": (
            _count_events(
                database=database,

                channel=(
                    "corporate_messenger"
                ),

                routing_status=(
                    "analysis_required"
                ),
            )
        ),
    }

    return templates.TemplateResponse(
        request=request,

        name="security_events.html",

        context={
            "request": request,

            "page_title": (
                "События безопасности"
            ),

            "active_page": (
                "security_events"
            ),

            "selected_channel": (
                channel
            ),

            "events": events,

            "stats": stats,
        },
    )
