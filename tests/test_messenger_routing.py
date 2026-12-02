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
    NormalizedMessengerEvent,
    parse_normalized_event,
)
from app.services.messenger_routing_service import (
    ROUTING_FULL_ANALYSIS_THRESHOLD,
    apply_messenger_routing,
    evaluate_messenger_routing,
)
from app.services.security_event_service import (
    create_security_event,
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


BASE_EVENT = {
    "schema_version": "1.0",

    "event_id": (
        "91111111-1111-4111-"
        "8111-111111111111"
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
        "conversation_id": (
            "chat-44"
        ),
        "previous_interaction_count": 84,
        "days_since_last_interaction": 1,
        "is_group_chat": False,
    },

    "payload": {
        "format": "text",
        "text": (
            "Привет. Совещание "
            "перенесли на 16:00."
        ),
    },

    "artifacts": [],
}


def parse_event(
    data: dict,
) -> NormalizedMessengerEvent:
    event = parse_normalized_event(
        data
    )

    assert isinstance(
        event,
        NormalizedMessengerEvent,
    )

    return event


def test_normal_known_colleague_is_filtered() -> None:
    event = parse_event(
        deepcopy(
            BASE_EVENT
        )
    )

    result = (
        evaluate_messenger_routing(
            event
        )
    )

    assert (
        result.score
        < ROUTING_FULL_ANALYSIS_THRESHOLD
    )

    assert (
        result.score
        == 0
    )

    assert (
        result.routing_status
        == "filtered"
    )

    assert (
        result.requires_full_analysis
        is False
    )

    assert (
        result.reasons
        == ()
    )


def test_first_contact_requires_analysis() -> None:
    data = deepcopy(
        BASE_EVENT
    )

    data["event_id"] = (
        "92222222-2222-4222-"
        "8222-222222222222"
    )

    data["context"][
        "previous_interaction_count"
    ] = 0

    data["context"][
        "days_since_last_interaction"
    ] = None

    data["payload"]["text"] = (
        "Здравствуйте. Я новый "
        "сотрудник отдела кадров. "
        "Завтра нужно подойти "
        "в кабинет 304."
    )

    event = parse_event(
        data
    )

    result = (
        evaluate_messenger_routing(
            event
        )
    )

    assert (
        result.score
        == 30
    )

    assert (
        result.routing_status
        == "analysis_required"
    )

    assert (
        result.requires_full_analysis
        is True
    )

    codes = {
        reason.code
        for reason
        in result.reasons
    }

    assert (
        "first_contact"
        in codes
    )


def test_known_compromised_colleague_requires_analysis() -> None:
    data = deepcopy(
        BASE_EVENT
    )

    data["event_id"] = (
        "93333333-3333-4333-"
        "8333-333333333333"
    )

    # Хорошо известный контакт.
    data["context"][
        "previous_interaction_count"
    ] = 84

    data["context"][
        "days_since_last_interaction"
    ] = 1

    data["payload"]["text"] = (
        "Срочно перейди по ссылке "
        "https://account-check.example.test/login "
        "и подтверди пароль, иначе "
        "доступ сегодня заблокируют."
    )

    event = parse_event(
        data
    )

    result = (
        evaluate_messenger_routing(
            event
        )
    )

    assert (
        result.score
        >= 60
    )

    assert (
        result.routing_status
        == "analysis_required"
    )

    assert (
        result.requires_full_analysis
        is True
    )

    codes = {
        reason.code
        for reason
        in result.reasons
    }

    assert (
        "contains_url"
        in codes
    )

    assert (
        "credential_request"
        in codes
    )

    assert (
        "urgency_or_threat"
        in codes
    )

    # Известный контакт не создаёт
    # отрицательный/доверительный сигнал.
    assert (
        "known_contact_safe"
        not in codes
    )


def test_external_sender_requires_analysis() -> None:
    data = deepcopy(
        BASE_EVENT
    )

    data["event_id"] = (
        "94444444-4444-4444-"
        "8444-444444444444"
    )

    data["sender"][
        "is_external"
    ] = True

    event = parse_event(
        data
    )

    result = (
        evaluate_messenger_routing(
            event
        )
    )

    assert (
        result.score
        >= 30
    )

    assert (
        result.requires_full_analysis
        is True
    )

    codes = {
        reason.code
        for reason
        in result.reasons
    }

    assert (
        "external_sender"
        in codes
    )


def test_url_alone_requires_analysis() -> None:
    data = deepcopy(
        BASE_EVENT
    )

    data["event_id"] = (
        "95555555-5555-4555-"
        "8555-555555555555"
    )

    data["payload"]["text"] = (
        "Посмотри, пожалуйста: "
        "https://example.test/document"
    )

    event = parse_event(
        data
    )

    result = (
        evaluate_messenger_routing(
            event
        )
    )

    assert (
        result.score
        >= 30
    )

    assert (
        result.requires_full_analysis
        is True
    )

    codes = {
        reason.code
        for reason
        in result.reasons
    }

    assert (
        "contains_url"
        in codes
    )


def test_urgency_alone_does_not_force_full_analysis() -> None:
    data = deepcopy(
        BASE_EVENT
    )

    data["event_id"] = (
        "96666666-6666-4666-"
        "8666-666666666666"
    )

    data["payload"]["text"] = (
        "Срочно подойди в переговорную."
    )

    event = parse_event(
        data
    )

    result = (
        evaluate_messenger_routing(
            event
        )
    )

    assert (
        result.score
        == 15
    )

    assert (
        result.requires_full_analysis
        is False
    )


def test_long_gap_is_context_not_automatic_phishing() -> None:
    data = deepcopy(
        BASE_EVENT
    )

    data["event_id"] = (
        "97777777-7777-4777-"
        "8777-777777777777"
    )

    data["context"][
        "previous_interaction_count"
    ] = 15

    data["context"][
        "days_since_last_interaction"
    ] = 120

    event = parse_event(
        data
    )

    result = (
        evaluate_messenger_routing(
            event
        )
    )

    assert (
        result.score
        == 15
    )

    assert (
        result.requires_full_analysis
        is False
    )


def test_routing_is_saved_to_security_event() -> None:
    data = deepcopy(
        BASE_EVENT
    )

    data["event_id"] = (
        "98888888-8888-4888-"
        "8888-888888888888"
    )

    data["context"][
        "previous_interaction_count"
    ] = 0

    event = parse_event(
        data
    )

    with Session(
        bind=test_engine
    ) as database:

        security_result = (
            create_security_event(
                database=database,
                event=event,
            )
        )

        apply_result = (
            apply_messenger_routing(
                database=database,
                security_event=(
                    security_result.record
                ),
                event=event,
            )
        )

        assert (
            apply_result.evaluated
            is True
        )

        record = database.get(
            SecurityEventRecord,
            security_result.record.id,
        )

        assert record is not None

        assert (
            record.processing_status
            == "routed"
        )

        assert (
            record.routing_status
            == "analysis_required"
        )

        assert (
            record.routing_risk_score
            == 30
        )

        assert (
            len(
                record.routing_reasons
            )
            == 1
        )

        assert (
            record.routing_reasons[0][
                "code"
            ]
            == "first_contact"
        )


def test_routing_is_idempotent() -> None:
    data = deepcopy(
        BASE_EVENT
    )

    data["event_id"] = (
        "99999999-9999-4999-"
        "8999-999999999999"
    )

    data["payload"]["text"] = (
        "https://example.test/login"
    )

    event = parse_event(
        data
    )

    with Session(
        bind=test_engine
    ) as database:

        security_result = (
            create_security_event(
                database=database,
                event=event,
            )
        )

        first = (
            apply_messenger_routing(
                database=database,
                security_event=(
                    security_result.record
                ),
                event=event,
            )
        )

        second = (
            apply_messenger_routing(
                database=database,
                security_event=(
                    security_result.record
                ),
                event=event,
            )
        )

        assert (
            first.evaluated
            is True
        )

        assert (
            second.evaluated
            is False
        )

        assert (
            first.result.score
            == second.result.score
        )

        assert (
            first.result.routing_status
            == second.result.routing_status
        )


def test_routing_reasons_do_not_store_raw_text() -> None:
    data = deepcopy(
        BASE_EVENT
    )

    data["event_id"] = (
        "90000000-0000-4000-"
        "8000-000000000001"
    )

    secret_text = (
        "Срочно подтверди пароль "
        "https://example.test/login"
    )

    data["payload"]["text"] = (
        secret_text
    )

    event = parse_event(
        data
    )

    with Session(
        bind=test_engine
    ) as database:

        security_result = (
            create_security_event(
                database=database,
                event=event,
            )
        )

        apply_messenger_routing(
            database=database,
            security_event=(
                security_result.record
            ),
            event=event,
        )

        record = database.get(
            SecurityEventRecord,
            security_result.record.id,
        )

        assert record is not None

        serialized = str(
            record.routing_reasons
        )

        assert (
            secret_text
            not in serialized
        )

        assert (
            "https://example.test/login"
            not in serialized
        )