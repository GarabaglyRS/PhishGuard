from __future__ import annotations

from copy import deepcopy

from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.db.models.security_event import (
    SecurityEventRecord,
)
from app.intake.schemas import (
    parse_normalized_event,
)
from app.services.security_event_service import (
    create_security_event,
    get_security_event_by_event_id,
)


test_engine = create_engine(
    "sqlite+pysqlite:///:memory:",
    connect_args={
        "check_same_thread": False,
    },
    poolclass=StaticPool,
)


Base.metadata.create_all(
    bind=test_engine
)


EMAIL_EVENT = {
    "schema_version": "1.0",

    "event_id": (
        "11111111-1111-4111-"
        "8111-111111111111"
    ),

    "channel": "email",

    "source_system": (
        "mail_collector_demo"
    ),

    "event_type": "message",

    "occurred_at": (
        "2026-09-12T12:30:00Z"
    ),

    "sender": {
        "address": (
            "sender@example.test"
        ),
        "is_external": True,
    },

    "recipients": [
        {
            "id": "employee-202",
            "address": (
                "employee@company.test"
            ),
        }
    ],

    "context": {
        "mailbox_id": "mailbox-12",
    },

    "payload": {
        "format": "eml",
    },

    "artifacts": [
        {
            "artifact_id": (
                "22222222-2222-4222-"
                "8222-222222222222"
            ),

            "type": "eml",

            "ref": (
                "collector://email/"
                "message-001.eml"
            ),

            "content_type": (
                "message/rfc822"
            ),
        }
    ],
}


MESSENGER_EVENT = {
    "schema_version": "1.0",

    "event_id": (
        "33333333-3333-4333-"
        "8333-333333333333"
    ),

    "channel": (
        "corporate_messenger"
    ),

    "source_system": (
        "messenger_demo"
    ),

    "event_type": "message",

    "occurred_at": (
        "2026-09-12T12:35:00+03:00"
    ),

    "sender": {
        "id": "employee-142",
        "is_external": False,
    },

    "recipients": [
        {
            "id": "employee-088",
        }
    ],

    "context": {
        "conversation_id": "chat-44",
        "previous_interaction_count": 27,
        "days_since_last_interaction": 2,
        "is_group_chat": False,
    },

    "payload": {
        "format": "text",
        "text": (
            "Срочно открой документ "
            "перед встречей."
        ),
    },

    "artifacts": [],
}


def test_email_security_event_is_saved() -> None:
    event = parse_normalized_event(
        EMAIL_EVENT
    )

    with Session(
        bind=test_engine
    ) as database:

        result = create_security_event(
            database=database,
            event=event,
        )

        assert (
            result.created
            is True
        )

        record = result.record

        assert isinstance(
            record,
            SecurityEventRecord,
        )

        assert (
            record.event_id
            == EMAIL_EVENT["event_id"]
        )

        assert (
            record.channel
            == "email"
        )

        assert (
            record.source_system
            == "mail_collector_demo"
        )

        assert (
            record.processing_status
            == "received"
        )

        assert (
            record.routing_status
            == "not_evaluated"
        )

        assert (
            record.routing_risk_score
            is None
        )

        assert (
            record.fast_risk_score
            is None
        )

        assert (
            record.decision
            is None
        )

        assert (
            record.primary_analysis_job_id
            is None
        )

        assert (
            record.sender_is_external
            is True
        )

        assert (
            record.recipient_count
            == 1
        )

        assert (
            record.artifact_count
            == 1
        )


def test_messenger_routing_context_is_saved() -> None:
    event = parse_normalized_event(
        MESSENGER_EVENT
    )

    with Session(
        bind=test_engine
    ) as database:

        result = create_security_event(
            database=database,
            event=event,
        )

        record = result.record

        assert (
            record.channel
            == "corporate_messenger"
        )

        assert (
            record.messenger_previous_interaction_count
            == 27
        )

        assert (
            record.messenger_days_since_last_interaction
            == 2
        )

        assert (
            record.messenger_is_group_chat
            is False
        )

        # Контекст сохранён,
        # но Routing ещё не выполнялся.
        assert (
            record.routing_risk_score
            is None
        )

        assert (
            record.routing_reasons
            == []
        )


def test_first_contact_is_not_phishing_verdict() -> None:
    data = deepcopy(
        MESSENGER_EVENT
    )

    data["event_id"] = (
        "44444444-4444-4444-"
        "8444-444444444444"
    )

    data["context"][
        "previous_interaction_count"
    ] = 0

    data["context"][
        "days_since_last_interaction"
    ] = None

    event = parse_normalized_event(
        data
    )

    with Session(
        bind=test_engine
    ) as database:

        result = create_security_event(
            database=database,
            event=event,
        )

        record = result.record

        assert (
            record.messenger_previous_interaction_count
            == 0
        )

        assert (
            record.routing_risk_score
            is None
        )

        assert (
            record.fast_risk_score
            is None
        )

        assert (
            record.decision
            is None
        )


def test_event_id_is_idempotent() -> None:
    data = deepcopy(
        EMAIL_EVENT
    )

    data["event_id"] = (
        "55555555-5555-4555-"
        "8555-555555555555"
    )

    event = parse_normalized_event(
        data
    )

    with Session(
        bind=test_engine
    ) as database:

        first = create_security_event(
            database=database,
            event=event,
        )

        second = create_security_event(
            database=database,
            event=event,
        )

        assert (
            first.created
            is True
        )

        assert (
            second.created
            is False
        )

        assert (
            first.record.id
            == second.record.id
        )

        stored = (
            get_security_event_by_event_id(
                database=database,
                event_id=data["event_id"],
            )
        )

        assert stored is not None

        assert (
            stored.id
            == first.record.id
        )


def test_raw_messenger_text_is_not_persisted() -> None:
    data = deepcopy(
        MESSENGER_EVENT
    )

    data["event_id"] = (
        "66666666-6666-4666-"
        "8666-666666666666"
    )

    sensitive_text = (
        "Секретный тестовый текст, "
        "который не должен попасть "
        "в SecurityEventRecord."
    )

    data["payload"][
        "text"
    ] = sensitive_text

    event = parse_normalized_event(
        data
    )

    with Session(
        bind=test_engine
    ) as database:

        result = create_security_event(
            database=database,
            event=event,
        )

        record = result.record

        assert not hasattr(
            record,
            "payload",
        )

        assert not hasattr(
            record,
            "text",
        )

        assert not hasattr(
            record,
            "message_text",
        )

        assert not hasattr(
            record,
            "sender_address",
        )

        assert not hasattr(
            record,
            "recipient_addresses",
        )


def test_email_transport_data_is_not_persisted() -> None:
    data = deepcopy(
        EMAIL_EVENT
    )

    data["event_id"] = (
        "77777777-7777-4777-"
        "8777-777777777777"
    )

    event = parse_normalized_event(
        data
    )

    with Session(
        bind=test_engine
    ) as database:

        result = create_security_event(
            database=database,
            event=event,
        )

        record = result.record

        assert not hasattr(
            record,
            "eml",
        )

        assert not hasattr(
            record,
            "artifact_ref",
        )

        assert not hasattr(
            record,
            "sender_address",
        )

        assert not hasattr(
            record,
            "recipient_addresses",
        )