from __future__ import annotations

from copy import deepcopy

import pytest

from pydantic import ValidationError

from app.intake.schemas import (
    NormalizedEmailEvent,
    NormalizedMessengerEvent,
    parse_normalized_event,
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
            "Привет. Посмотри, пожалуйста, "
            "документ перед встречей."
        ),
    },

    "artifacts": [],
}


def test_email_event_is_valid() -> None:
    event = parse_normalized_event(
        EMAIL_EVENT
    )

    assert isinstance(
        event,
        NormalizedEmailEvent,
    )

    assert (
        event.channel
        == "email"
    )

    assert (
        event.source_system
        == "mail_collector_demo"
    )

    assert (
        len(event.artifacts)
        == 1
    )

    assert (
        event.artifacts[0].type
        == "eml"
    )


def test_messenger_event_is_valid() -> None:
    event = parse_normalized_event(
        MESSENGER_EVENT
    )

    assert isinstance(
        event,
        NormalizedMessengerEvent,
    )

    assert (
        event.channel
        == "corporate_messenger"
    )

    assert (
        event.context
        .previous_interaction_count
        == 27
    )

    assert (
        event.payload.text
        is not None
    )


def test_first_contact_is_context_not_phishing() -> None:
    data = deepcopy(
        MESSENGER_EVENT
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

    assert (
        event.context
        .previous_interaction_count
        == 0
    )

    # В контракте намеренно нет
    # phishing/risk результата.
    assert not hasattr(
        event,
        "risk_score",
    )

    assert not hasattr(
        event,
        "phishing",
    )


def test_email_requires_eml_artifact() -> None:
    data = deepcopy(
        EMAIL_EVENT
    )

    data["artifacts"] = []

    with pytest.raises(
        ValidationError
    ):
        parse_normalized_event(
            data
        )


def test_messenger_requires_text_or_artifact() -> None:
    data = deepcopy(
        MESSENGER_EVENT
    )

    data["payload"]["text"] = "   "

    data["artifacts"] = []

    with pytest.raises(
        ValidationError
    ):
        parse_normalized_event(
            data
        )


def test_negative_interaction_count_is_rejected() -> None:
    data = deepcopy(
        MESSENGER_EVENT
    )

    data["context"][
        "previous_interaction_count"
    ] = -1

    with pytest.raises(
        ValidationError
    ):
        parse_normalized_event(
            data
        )


def test_naive_timestamp_is_rejected() -> None:
    data = deepcopy(
        EMAIL_EVENT
    )

    data["occurred_at"] = (
        "2026-09-12T12:30:00"
    )

    with pytest.raises(
        ValidationError
    ):
        parse_normalized_event(
            data
        )


def test_collection_module_cannot_set_risk() -> None:
    """
    Фиксируем архитектурную границу:

    Collection Module не имеет права
    передавать собственный итог анализа.
    """

    data = deepcopy(
        EMAIL_EVENT
    )

    data["risk_score"] = 99
    data["risk_level"] = "high"
    data["phishing"] = True

    with pytest.raises(
        ValidationError
    ):
        parse_normalized_event(
            data
        )


def test_unknown_channel_is_rejected() -> None:
    data = deepcopy(
        MESSENGER_EVENT
    )

    data["channel"] = "telegram"

    with pytest.raises(
        ValidationError
    ):
        parse_normalized_event(
            data
        )


def test_party_requires_identity() -> None:
    data = deepcopy(
        MESSENGER_EVENT
    )

    data["sender"] = {
        "is_external": False,
    }

    with pytest.raises(
        ValidationError
    ):
        parse_normalized_event(
            data
        )