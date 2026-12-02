from __future__ import annotations

from typing import Literal
from uuid import UUID

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    status,
)
from pydantic import (
    BaseModel,
    ConfigDict,
)
from sqlalchemy.orm import Session

from app.db.session import (
    get_db,
)
from app.intake.schemas import (
    NormalizedEmailEvent,
    NormalizedEvent,
    NormalizedMessengerEvent,
)
from app.services.automatic_email_analysis_job_service import (
    prepare_automatic_email_analysis_job,
    run_automatic_email_analysis_job,
)
from app.services.automatic_email_office_analysis_service import (
    run_automatic_email_office_analysis,
)
from app.services.automatic_messenger_analysis_job_service import (
    prepare_automatic_messenger_analysis_job,
    run_automatic_messenger_analysis_job,
)
from app.services.automatic_messenger_file_analysis_job_service import (
    build_messenger_pdf_artifact_payload,
    prepare_automatic_messenger_pdf_job,
    run_automatic_messenger_pdf_job,
)
from app.services.messenger_routing_service import (
    apply_messenger_routing,
)
from app.services.security_event_service import (
    create_security_event,
)


router = APIRouter(
    prefix="/api/v1/intake",
    tags=[
        "Автоматический приём событий"
    ],
)


class IntakeAcceptedResponse(
    BaseModel
):
    """
    Краткое подтверждение приёма
    нормализованного события.

    Raw payload клиенту
    намеренно не возвращается.
    """

    model_config = ConfigDict(
        extra="forbid"
    )

    accepted: Literal[
        True
    ] = True

    event_id: UUID

    channel: Literal[
        "email",
        "corporate_messenger",
    ]

    source_system: str

    processing_status: Literal[
        "accepted"
    ] = "accepted"

    schema_version: Literal[
        "1.0"
    ] = "1.0"


def _build_email_artifact_payload(
    event: NormalizedEmailEvent,
) -> dict:
    """
    Возвращает privacy-safe ссылку
    на EML artifact.

    Сырые bytes EML здесь
    не сохраняются.
    """

    for artifact in event.artifacts:

        if artifact.type == "eml":

            return {
                "artifact_id": str(
                    artifact.artifact_id
                ),

                "type": (
                    artifact.type
                ),

                "ref": (
                    artifact.ref
                ),

                "filename": (
                    artifact.filename
                ),

                "content_type": (
                    artifact.content_type
                ),

                "sha256": (
                    artifact.sha256
                ),

                "size_bytes": (
                    artifact.size_bytes
                ),
            }

    raise RuntimeError(
        "Email Event не содержит "
        "EML-артефакт."
    )


def _get_messenger_text(
    event: NormalizedMessengerEvent,
) -> str:
    """
    Возвращает текст Messenger Event
    только для текущего выполнения.

    Raw text не сохраняется
    в SecurityEventRecord.
    """

    return (
        event.payload.text
        or ""
    ).strip()


def _has_single_pdf_attachment(
    event: NormalizedMessengerEvent,
) -> bool:
    """
    Backward-compatible имя функции.

    Automatic Messenger File pipeline
    теперь поддерживает ровно один
    анализируемый документ:

        PDF
        DOCX
        XLSX

    Старое имя пока сохраняем,
    чтобы не ломать существующие
    tests и imports.
    """

    supported_types = {
        "pdf",
        "docx",
        "xlsx",
    }

    document_count = sum(
        artifact.type
        in supported_types

        for artifact
        in event.artifacts
    )

    return (
        document_count
        == 1
    )


@router.post(
    "/events",
    response_model=(
        IntakeAcceptedResponse
    ),
    status_code=(
        status.HTTP_202_ACCEPTED
    ),
    summary=(
        "Принять нормализованное "
        "событие от модуля сбора"
    ),
)
def accept_normalized_event(
    event: NormalizedEvent,

    background_tasks: BackgroundTasks,

    database: Session = Depends(
        get_db
    ),
) -> IntakeAcceptedResponse:
    """
    Единая точка входа
    автоматического контура.

    Email:
        SecurityEvent
            ->
        Email automatic AnalysisJob
            ->
        Email Analyzer
            ->
        attachment pipeline.

    Messenger:
        SecurityEvent
            ->
        Routing
            ->
        optional Text Fast
            ->
        optional File Fast
        PDF / DOCX / XLSX
            ->
        optional Deep
            ->
        Decision Policy.

    Routing score и phishing risk
    не складываются.
    """

    security_event_result = (
        create_security_event(
            database=database,
            event=event,
        )
    )

    security_event = (
        security_event_result.record
    )

    # =========================================
    # EMAIL
    # =========================================

    if isinstance(
        event,
        NormalizedEmailEvent,
    ):

        preparation = (
            prepare_automatic_email_analysis_job(
                database=database,

                security_event=(
                    security_event
                ),

                event=event,
            )
        )

        # Повторная доставка event_id
        # не запускает второй Email job.
        if preparation.created:

            artifact_payload = (
                _build_email_artifact_payload(
                    event
                )
            )

            background_tasks.add_task(
                run_automatic_email_analysis_job,

                bind=(
                    database.get_bind()
                ),

                security_event_id=(
                    security_event.id
                ),

                job_id=(
                    preparation.job_id
                ),

                artifact=(
                    artifact_payload
                ),
            )
            background_tasks.add_task(
    run_automatic_email_office_analysis,

    bind=(
        database.get_bind()
    ),

    security_event_id=(
        security_event.id
    ),

    email_job_id=(
        preparation.job_id
    ),

    artifact=(
        artifact_payload
    ),
)

    # =========================================
    # CORPORATE MESSENGER
    # =========================================

    elif isinstance(
        event,
        NormalizedMessengerEvent,
    ):

        # Routing дешёвый и выполняется
        # сразу, пока исходный payload
        # доступен в NormalizedEvent.
        routing_apply = (
            apply_messenger_routing(
                database=database,

                security_event=(
                    security_event
                ),

                event=event,
            )
        )

        if (
            routing_apply
            .result
            .requires_full_analysis
        ):

            raw_text = (
                _get_messenger_text(
                    event
                )
            )

            # ---------------------------------
            # TEXT FAST
            # ---------------------------------
            #
            # Если текст существует,
            # Text job создаётся первым
            # и становится primary.
            # ---------------------------------

            if raw_text:

                text_preparation = (
                    prepare_automatic_messenger_analysis_job(
                        database=database,

                        security_event=(
                            security_event
                        ),

                        event=event,
                    )
                )

                if (
                    text_preparation
                    .created
                ):

                    background_tasks.add_task(
                        run_automatic_messenger_analysis_job,

                        bind=(
                            database.get_bind()
                        ),

                        security_event_id=(
                            security_event.id
                        ),

                        job_id=(
                            text_preparation
                            .job_id
                        ),

                        raw_text=(
                            raw_text
                        ),
                    )

            # ---------------------------------
            # FILE FAST
            # ---------------------------------
            #
            # Поддерживаем:
            #
            # PDF
            # DOCX
            # XLSX
            #
            # Если есть Text job,
            # File job становится child.
            #
            # Если текста нет,
            # File job становится primary.
            # ---------------------------------

            if (
                _has_single_pdf_attachment(
                    event
                )
            ):

                file_preparation = (
                    prepare_automatic_messenger_pdf_job(
                        database=database,

                        security_event=(
                            security_event
                        ),

                        event=event,
                    )
                )

                if (
                    file_preparation
                    .created
                ):

                    artifact_payload = (
                        build_messenger_pdf_artifact_payload(
                            event
                        )
                    )

                    background_tasks.add_task(
                        run_automatic_messenger_pdf_job,

                        bind=(
                            database.get_bind()
                        ),

                        security_event_id=(
                            security_event.id
                        ),

                        job_id=(
                            file_preparation
                            .job_id
                        ),

                        artifact=(
                            artifact_payload
                        ),
                    )

    return (
        IntakeAcceptedResponse(
            event_id=(
                event.event_id
            ),

            channel=(
                event.channel
            ),

            source_system=(
                event.source_system
            ),
        )
    )