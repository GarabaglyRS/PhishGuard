# from __future__ import annotations

# import logging

# from dataclasses import dataclass

# from sqlalchemy.orm import Session

# from app.analyzers.text.analyzer import (
#     analyze_text,
# )
# from app.db.models.analysis import (
#     AnalysisJobRecord,
# )
# from app.db.models.security_event import (
#     SecurityEventRecord,
# )
# from app.intake.schemas import (
#     NormalizedMessengerEvent,
# )
# from app.services.analysis_history_service import (
#     save_text_analysis,
# )
# from app.services.analysis_job_service import (
#     create_analysis_job,
#     get_analysis_job,
#     mark_job_completed,
#     mark_job_failed,
#     mark_job_running,
# )


# logger = logging.getLogger(
#     "uvicorn.error"
# )


# SYSTEM_AUTOMATION_OWNER_SESSION_ID = (
#     "00000000-0000-0000-"
#     "0000-000000000001"
# )


# @dataclass(
#     frozen=True
# )
# class AutomaticMessengerJobPreparation:
#     """
#     Результат подготовки
#     автоматического Text job
#     для Messenger Event.
#     """

#     job_id: str

#     created: bool


# def prepare_automatic_messenger_analysis_job(
#     *,
#     database: Session,
#     security_event: SecurityEventRecord,
#     event: NormalizedMessengerEvent,
# ) -> AutomaticMessengerJobPreparation:
#     """
#     Создаёт automatic AnalysisJob
#     для сообщения Messenger,
#     прошедшего Routing.

#     Важно:

#     routing_risk_score
#     НЕ становится phishing risk.

#     Полный phishing-анализ выполняется
#     существующим Text Analyzer.

#     Функция вызывается только для
#     Messenger Event с:

#         routing_status =
#         analysis_required

#     и непустым текстом.
#     """

#     if (
#         security_event.channel
#         != "corporate_messenger"
#     ):
#         raise ValueError(
#             "SecurityEvent не является "
#             "событием корпоративного "
#             "мессенджера."
#         )

#     if (
#         security_event.event_id
#         != str(
#             event.event_id
#         )
#     ):
#         raise ValueError(
#             "event_id не соответствует "
#             "SecurityEventRecord."
#         )

#     if (
#         security_event.routing_status
#         != "analysis_required"
#     ):
#         raise ValueError(
#             "Полный Messenger Analysis "
#             "разрешён только после "
#             "Routing со статусом "
#             "analysis_required."
#         )

#     raw_text = (
#         event.payload.text
#         or ""
#     ).strip()

#     if not raw_text:
#         raise ValueError(
#             "MSG-AUTO-A требует "
#             "текст сообщения. "
#             "Messenger attachments будут "
#             "обработаны отдельным этапом."
#         )

#     if (
#         security_event
#         .primary_analysis_job_id
#         is not None
#     ):
#         existing_job = (
#             get_analysis_job(
#                 database=database,
#                 job_id=(
#                     security_event
#                     .primary_analysis_job_id
#                 ),
#             )
#         )

#         if existing_job is None:
#             raise RuntimeError(
#                 "SecurityEvent ссылается "
#                 "на отсутствующий "
#                 "AnalysisJob."
#             )

#         return (
#             AutomaticMessengerJobPreparation(
#                 job_id=existing_job.id,
#                 created=False,
#             )
#         )

#     job = create_analysis_job(
#         database=database,

#         owner_session_id=(
#             SYSTEM_AUTOMATION_OWNER_SESSION_ID
#         ),

#         # Используем существующий
#         # Text pipeline.
#         analysis_type="text",

#         mode="automatic",
#     )

#     security_event.primary_analysis_job_id = (
#         job.id
#     )

#     security_event.processing_status = (
#         "queued_fast"
#     )

#     security_event.error_message = None

#     database.commit()

#     database.refresh(
#         security_event
#     )

#     return AutomaticMessengerJobPreparation(
#         job_id=job.id,
#         created=True,
#     )


# def _normalize_risk_level(
#     value,
# ) -> str:
#     """
#     Поддерживает как обычную строку,
#     так и Enum-like значение.
#     """

#     return str(
#         getattr(
#             value,
#             "value",
#             value,
#         )
#     )


# def run_automatic_messenger_analysis_job(
#     *,
#     bind,
#     security_event_id: str,
#     job_id: str,
#     raw_text: str,
# ) -> None:
#     """
#     Выполняет полный анализ текста
#     Messenger Event.

#     Используется тот же analyze_text(),
#     что и в ручной проверке:

#         rules
#         + mDeBERTa
#         + URL extraction
#         + URL Analyzer
#         + Text Risk Engine.

#     Raw Messenger text передаётся
#     только в память worker и
#     не сохраняется в SecurityEvent.
#     """

#     with Session(
#         bind=bind
#     ) as database:

#         try:

#             security_event = database.get(
#                 SecurityEventRecord,
#                 security_event_id,
#             )

#             if security_event is None:
#                 raise RuntimeError(
#                     "SecurityEvent не найден."
#                 )

#             job = database.get(
#                 AnalysisJobRecord,
#                 job_id,
#             )

#             if job is None:
#                 raise RuntimeError(
#                     "AnalysisJob не найден."
#                 )

#             if (
#                 security_event
#                 .primary_analysis_job_id
#                 != job_id
#             ):
#                 raise RuntimeError(
#                     "AnalysisJob не связан "
#                     "с указанным "
#                     "SecurityEvent."
#                 )

#             if (
#                 security_event.routing_status
#                 != "analysis_required"
#             ):
#                 raise RuntimeError(
#                     "Messenger Event не прошёл "
#                     "Routing для полного анализа."
#                 )

#             prepared_text = (
#                 raw_text
#                 or ""
#             ).strip()

#             if not prepared_text:
#                 raise RuntimeError(
#                     "Текст Messenger Event "
#                     "отсутствует."
#                 )

#             mark_job_running(
#                 database=database,

#                 job_id=job_id,

#                 progress=10,

#                 stage=(
#                     "Подготавливается "
#                     "анализ сообщения"
#                 ),
#             )

#             security_event = database.get(
#                 SecurityEventRecord,
#                 security_event_id,
#             )

#             if security_event is None:
#                 raise RuntimeError(
#                     "SecurityEvent не найден."
#                 )

#             security_event.processing_status = (
#                 "analyzing_fast"
#             )

#             database.commit()

#             mark_job_running(
#                 database=database,

#                 job_id=job_id,

#                 progress=25,

#                 stage=(
#                     "Выполняется Text / NLP "
#                     "анализ сообщения"
#                 ),
#             )

#             # Единое аналитическое ядро.
#             result = analyze_text(
#                 prepared_text
#             )

#             mark_job_running(
#                 database=database,

#                 job_id=job_id,

#                 progress=90,

#                 stage=(
#                     "Сохраняется результат"
#                 ),
#             )

#             record = save_text_analysis(
#                 result=result,
#                 database=database,
#             )

#             risk_level = (
#                 _normalize_risk_level(
#                     result.risk_level
#                 )
#             )

#             mark_job_completed(
#                 database=database,

#                 job_id=job_id,

#                 result_record_id=(
#                     record.id
#                 ),

#                 result_score=(
#                     result.score
#                 ),

#                 result_risk_level=(
#                     risk_level
#                 ),
#             )

#             security_event = database.get(
#                 SecurityEventRecord,
#                 security_event_id,
#             )

#             if security_event is None:
#                 raise RuntimeError(
#                     "SecurityEvent не найден "
#                     "после анализа."
#                 )

#             # Это уже phishing Fast risk,
#             # а не Routing score.
#             security_event.fast_risk_score = (
#                 result.score
#             )

#             security_event.fast_risk_level = (
#                 risk_level
#             )

#             security_event.processing_status = (
#                 "fast_completed"
#             )

#             # Decision Policy появится
#             # отдельным этапом.
#             security_event.decision = None

#             security_event.error_message = None

#             database.commit()

#         except Exception:

#             database.rollback()

#             logger.exception(
#                 "Automatic Messenger "
#                 "analysis failed"
#             )

#             try:

#                 mark_job_failed(
#                     database=database,

#                     job_id=job_id,

#                     public_message=(
#                         "Не удалось завершить "
#                         "автоматический анализ "
#                         "сообщения."
#                     ),
#                 )

#             except Exception:

#                 logger.exception(
#                     "Could not mark automatic "
#                     "Messenger job as failed"
#                 )

#             try:

#                 security_event = database.get(
#                     SecurityEventRecord,
#                     security_event_id,
#                 )

#                 if security_event is not None:

#                     security_event.processing_status = (
#                         "failed"
#                     )

#                     security_event.error_message = (
#                         "Не удалось завершить "
#                         "автоматический анализ "
#                         "сообщения."
#                     )

#                     database.commit()

#             except Exception:

#                 database.rollback()

#                 logger.exception(
#                     "Could not mark "
#                     "SecurityEvent as failed"
#                 )


from __future__ import annotations

import logging

from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.analyzers.text.analyzer import (
    analyze_text,
)
from app.db.models.analysis import (
    AnalysisJobRecord,
    utc_now,
)
from app.db.models.security_event import (
    SecurityEventRecord,
)
from app.intake.schemas import (
    NormalizedMessengerEvent,
)
from app.services.analysis_history_service import (
    save_text_analysis,
)
from app.services.analysis_job_service import (
    create_analysis_job,
    get_analysis_job,
    mark_job_completed,
    mark_job_failed,
    mark_job_running,
)
from app.services.decision_policy_service import (
    evaluate_decision_policy,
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
class AutomaticMessengerJobPreparation:
    """
    Результат подготовки
    автоматического Text job
    для Messenger Event.
    """

    job_id: str
    created: bool


def prepare_automatic_messenger_analysis_job(
    *,
    database: Session,
    security_event: SecurityEventRecord,
    event: NormalizedMessengerEvent,
) -> AutomaticMessengerJobPreparation:
    """
    Создаёт automatic AnalysisJob
    для сообщения Messenger,
    прошедшего Routing.

    routing_risk_score
    НЕ становится phishing risk.

    Полный phishing-анализ выполняется
    существующим Text Analyzer.
    """

    if (
        security_event.channel
        != "corporate_messenger"
    ):
        raise ValueError(
            "SecurityEvent не является "
            "событием корпоративного "
            "мессенджера."
        )

    if (
        security_event.event_id
        != str(event.event_id)
    ):
        raise ValueError(
            "event_id не соответствует "
            "SecurityEventRecord."
        )

    if (
        security_event.routing_status
        != "analysis_required"
    ):
        raise ValueError(
            "Полный Messenger Analysis "
            "разрешён только после "
            "Routing со статусом "
            "analysis_required."
        )

    raw_text = (
        event.payload.text
        or ""
    ).strip()

    if not raw_text:
        raise ValueError(
            "MSG-AUTO-A требует "
            "текст сообщения. "
            "Messenger attachments будут "
            "обработаны отдельным этапом."
        )

    if (
        security_event
        .primary_analysis_job_id
        is not None
    ):
        existing_job = (
            get_analysis_job(
                database=database,
                job_id=(
                    security_event
                    .primary_analysis_job_id
                ),
            )
        )

        if existing_job is None:
            raise RuntimeError(
                "SecurityEvent ссылается "
                "на отсутствующий "
                "AnalysisJob."
            )

        return AutomaticMessengerJobPreparation(
            job_id=existing_job.id,
            created=False,
        )

    job = create_analysis_job(
        database=database,

        owner_session_id=(
            SYSTEM_AUTOMATION_OWNER_SESSION_ID
        ),

        analysis_type="text",

        mode="automatic",
    )

    security_event.primary_analysis_job_id = (
        job.id
    )

    security_event.processing_status = (
        "queued_fast"
    )

    security_event.error_message = None

    database.commit()

    database.refresh(
        security_event
    )

    return AutomaticMessengerJobPreparation(
        job_id=job.id,
        created=True,
    )


def _normalize_risk_level(
    value,
) -> str:
    """
    Поддерживает обычную строку
    и Enum-like значение.
    """

    return str(
        getattr(
            value,
            "value",
            value,
        )
    )


def _apply_text_only_decision_policy(
    *,
    security_event: SecurityEventRecord,
    fast_score: int,
) -> None:
    """
    Формирует Decision только для
    Messenger Event без вложений.

    Если у события есть attachment,
    окончательное решение здесь
    принимать нельзя:

        Text Fast
        ->
        PDF Fast
        ->
        optional Deep
        ->
        Decision Policy

    Поэтому Messenger + PDF
    завершает Decision в файловом pipeline.
    """

    if security_event.artifact_count > 0:
        security_event.decision = None
        security_event.decision_reasons = []
        security_event.evaluated_at = None
        return

    result = evaluate_decision_policy(
        fast_scores=[
            int(fast_score)
        ],

        decisive_fast_signal=False,

        deep_triggered=False,

        deep_status=None,

        deep_decision=None,

        processing_failed=False,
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


def run_automatic_messenger_analysis_job(
    *,
    bind,
    security_event_id: str,
    job_id: str,
    raw_text: str,
) -> None:
    """
    Выполняет полный анализ текста
    Messenger Event.

    Используется тот же analyze_text(),
    что и в ручной проверке:

        rules
        + mDeBERTa
        + URL extraction
        + URL Analyzer
        + Text Risk Engine.

    Для Messenger без PDF
    после Fast применяется
    Decision Policy.

    Для Messenger с PDF
    окончательное решение откладывается
    до файлового Fast/Deep pipeline.

    Raw Messenger text
    в SecurityEvent не сохраняется.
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
                    "с указанным "
                    "SecurityEvent."
                )

            if (
                security_event.routing_status
                != "analysis_required"
            ):
                raise RuntimeError(
                    "Messenger Event не прошёл "
                    "Routing для полного анализа."
                )

            prepared_text = (
                raw_text
                or ""
            ).strip()

            if not prepared_text:
                raise RuntimeError(
                    "Текст Messenger Event "
                    "отсутствует."
                )

            mark_job_running(
                database=database,

                job_id=job_id,

                progress=10,

                stage=(
                    "Подготавливается "
                    "анализ сообщения"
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

            mark_job_running(
                database=database,

                job_id=job_id,

                progress=25,

                stage=(
                    "Выполняется Text / NLP "
                    "анализ сообщения"
                ),
            )

            result = analyze_text(
                prepared_text
            )

            mark_job_running(
                database=database,

                job_id=job_id,

                progress=90,

                stage=(
                    "Сохраняется результат"
                ),
            )

            record = save_text_analysis(
                result=result,
                database=database,
            )

            risk_level = (
                _normalize_risk_level(
                    result.risk_level
                )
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
                    risk_level
                ),
            )

            security_event = database.get(
                SecurityEventRecord,
                security_event_id,
            )

            if security_event is None:
                raise RuntimeError(
                    "SecurityEvent не найден "
                    "после анализа."
                )

            security_event.fast_risk_score = (
                result.score
            )

            security_event.fast_risk_level = (
                risk_level
            )

            security_event.processing_status = (
                "fast_completed"
            )

            security_event.error_message = None

            # =========================================
            # Decision Policy
            #
            # Только для Messenger без PDF.
            #
            # При наличии PDF окончательное
            # решение сформирует файловый pipeline
            # после Fast / optional Deep.
            # =========================================

            _apply_text_only_decision_policy(
                security_event=security_event,
                fast_score=result.score,
            )

            database.commit()

        except Exception:

            database.rollback()

            logger.exception(
                "Automatic Messenger "
                "analysis failed"
            )

            try:

                mark_job_failed(
                    database=database,

                    job_id=job_id,

                    public_message=(
                        "Не удалось завершить "
                        "автоматический анализ "
                        "сообщения."
                    ),
                )

            except Exception:

                logger.exception(
                    "Could not mark automatic "
                    "Messenger job as failed"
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
                        "автоматический анализ "
                        "сообщения."
                    )

                    # Техническая ошибка
                    # не является HIGH phishing.
                    security_event.decision = (
                        "soc_review"
                    )

                    security_event.decision_reasons = [
                        {
                            "code": (
                                "processing_error"
                            ),

                            "title": (
                                "Автоматическая обработка "
                                "завершилась технической ошибкой"
                            ),
                        }
                    ]

                    security_event.evaluated_at = (
                        utc_now()
                    )

                    database.commit()

            except Exception:

                database.rollback()

                logger.exception(
                    "Could not mark "
                    "SecurityEvent as failed"
                )