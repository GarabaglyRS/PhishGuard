from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.models.security_event import (
    SecurityEventRecord,
)
from app.intake.schemas import (
    NormalizedEvent,
    NormalizedMessengerEvent,
)


@dataclass(
    frozen=True
)
class SecurityEventCreateResult:
    """
    Результат идемпотентного
    сохранения Security Event.
    """

    record: SecurityEventRecord

    created: bool


def get_security_event(
    *,
    database: Session,
    record_id: str,
) -> SecurityEventRecord | None:
    """
    Возвращает Security Event
    по внутреннему ID записи.
    """

    return database.get(
        SecurityEventRecord,
        record_id,
    )


def get_security_event_by_event_id(
    *,
    database: Session,
    event_id: str,
) -> SecurityEventRecord | None:
    """
    Возвращает Security Event
    по event_id из Collection Module.
    """

    statement = (
        select(
            SecurityEventRecord
        )
        .where(
            SecurityEventRecord.event_id
            == event_id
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


def create_security_event(
    *,
    database: Session,
    event: NormalizedEvent,
) -> SecurityEventCreateResult:
    """
    Идемпотентно сохраняет
    нормализованное автоматическое
    событие.

    В таблицу намеренно НЕ попадают:

    - raw messenger text;
    - EML;
    - содержимое вложений;
    - полный sender address;
    - recipient addresses;
    - artifact refs;
    - phishing verdict от collector.

    Сохраняются только безопасные
    метаданные и контекст,
    необходимый будущему pipeline.
    """

    event_id = str(
        event.event_id
    )

    existing = (
        get_security_event_by_event_id(
            database=database,
            event_id=event_id,
        )
    )

    if existing is not None:
        return SecurityEventCreateResult(
            record=existing,
            created=False,
        )

    messenger_previous_interaction_count = None

    messenger_days_since_last_interaction = None

    messenger_is_group_chat = None

    if isinstance(
        event,
        NormalizedMessengerEvent,
    ):
        messenger_previous_interaction_count = (
            event.context
            .previous_interaction_count
        )

        messenger_days_since_last_interaction = (
            event.context
            .days_since_last_interaction
        )

        messenger_is_group_chat = (
            event.context
            .is_group_chat
        )

    record = SecurityEventRecord(
        event_id=event_id,

        schema_version=(
            event.schema_version
        ),

        channel=event.channel,

        source_system=(
            event.source_system
        ),

        event_type=(
            event.event_type
        ),

        occurred_at=(
            event.occurred_at
        ),

        sender_is_external=(
            event.sender.is_external
        ),

        recipient_count=len(
            event.recipients
        ),

        artifact_count=len(
            event.artifacts
        ),

        messenger_previous_interaction_count=(
            messenger_previous_interaction_count
        ),

        messenger_days_since_last_interaction=(
            messenger_days_since_last_interaction
        ),

        messenger_is_group_chat=(
            messenger_is_group_chat
        ),

        processing_status=(
            "received"
        ),

        routing_status=(
            "not_evaluated"
        ),

        routing_risk_score=None,

        routing_reasons=[],

        primary_analysis_job_id=None,

        fast_risk_score=None,

        fast_risk_level=None,

        deep_triggered=False,

        deep_trigger_reasons=[],

        decision=None,

        decision_reasons=[],

        error_message=None,
    )

    database.add(
        record
    )

    try:
        database.commit()

    except IntegrityError:
        """
        Защита от гонки:

        два параллельных запроса
        могут одновременно проверить
        отсутствие event_id.

        Уникальное ограничение БД
        остаётся финальной гарантией.
        """

        database.rollback()

        existing = (
            get_security_event_by_event_id(
                database=database,
                event_id=event_id,
            )
        )

        if existing is None:
            raise

        return SecurityEventCreateResult(
            record=existing,
            created=False,
        )

    database.refresh(
        record
    )

    return SecurityEventCreateResult(
        record=record,
        created=True,
    )