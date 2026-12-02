from __future__ import annotations

import json

from pathlib import Path

from collector_stub.events import (
    build_email_event,
    build_messenger_event,
)


def test_email_fixture_is_normalized(
    tmp_path: Path,
) -> None:
    fixture = (
        tmp_path
        / "mail.eml"
    )

    fixture.write_text(
        (
            "Date: Sat, 12 Sep 2026 "
            "10:00:00 +0300\n"
            "From: External "
            "<sender@example.test>\n"
            "To: employee@company.test\n"
            "Message-ID: "
            "<test-email@example.test>\n"
            "Subject: Test\n"
            "Content-Type: "
            "text/plain; charset=utf-8\n"
            "\n"
            "Test message.\n"
        ),
        encoding="utf-8",
    )

    event = build_email_event(
        fixture_path=fixture,
        corporate_domain=(
            "company.test"
        ),
    )

    assert (
        event["channel"]
        == "email"
    )

    assert (
        event["sender"][
            "is_external"
        ]
        is True
    )

    assert (
        len(
            event["recipients"]
        )
        == 1
    )

    assert (
        len(
            event["artifacts"]
        )
        == 1
    )

    artifact = (
        event["artifacts"][0]
    )

    assert (
        artifact["type"]
        == "eml"
    )

    assert (
        len(
            artifact["sha256"]
        )
        == 64
    )

    assert (
        "routing_risk_score"
        not in event
    )

    assert (
        "fast_risk_score"
        not in event
    )

    assert (
        "phishing"
        not in event
    )


def test_messenger_fixture_is_normalized(
    tmp_path: Path,
) -> None:
    fixture = (
        tmp_path
        / "message.json"
    )

    fixture.write_text(
        json.dumps(
            {
                "message_id": (
                    "msg-test-001"
                ),

                "source_system": (
                    "messenger_demo"
                ),

                "timestamp": (
                    "2026-09-12"
                    "T10:30:00+03:00"
                ),

                "sender": {
                    "id": "employee-1",
                    "is_external": False,
                },

                "recipients": [
                    {
                        "id": "employee-2"
                    }
                ],

                "conversation": {
                    "conversation_id": (
                        "chat-1"
                    ),

                    "previous_interaction_count": (
                        0
                    ),

                    "days_since_last_interaction": (
                        None
                    ),

                    "is_group_chat": False,
                },

                "text": (
                    "Здравствуйте."
                ),
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    event = (
        build_messenger_event(
            fixture_path=fixture
        )
    )

    assert (
        event["channel"]
        == "corporate_messenger"
    )

    assert (
        event["context"][
            "previous_interaction_count"
        ]
        == 0
    )

    assert (
        event["payload"]["text"]
        == "Здравствуйте."
    )

    assert (
        "routing_risk_score"
        not in event
    )

    assert (
        "fast_risk_score"
        not in event
    )


def test_event_ids_are_deterministic(
    tmp_path: Path,
) -> None:
    fixture = (
        tmp_path
        / "message.json"
    )

    fixture.write_text(
        json.dumps(
            {
                "message_id": (
                    "stable-message"
                ),

                "source_system": (
                    "messenger_demo"
                ),

                "timestamp": (
                    "2026-09-12"
                    "T10:30:00+03:00"
                ),

                "sender": {
                    "id": "employee-1",
                    "is_external": False,
                },

                "recipients": [
                    {
                        "id": "employee-2"
                    }
                ],

                "conversation": {
                    "conversation_id": (
                        "chat-1"
                    ),

                    "previous_interaction_count": (
                        10
                    ),

                    "days_since_last_interaction": (
                        1
                    ),

                    "is_group_chat": False,
                },

                "text": "Тест.",
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    first = build_messenger_event(
        fixture_path=fixture
    )

    second = build_messenger_event(
        fixture_path=fixture
    )

    assert (
        first["event_id"]
        == second["event_id"]
    )


def test_known_contact_is_not_marked_safe(
    tmp_path: Path,
) -> None:
    """
    Collector передаёт контекст,
    но не принимает решение
    о безопасности сообщения.
    """

    fixture = (
        tmp_path
        / "known_contact.json"
    )

    fixture.write_text(
        json.dumps(
            {
                "message_id": (
                    "known-contact"
                ),

                "source_system": (
                    "messenger_demo"
                ),

                "timestamp": (
                    "2026-09-12"
                    "T10:30:00+03:00"
                ),

                "sender": {
                    "id": "employee-1",
                    "is_external": False,
                },

                "recipients": [
                    {
                        "id": "employee-2"
                    }
                ],

                "conversation": {
                    "conversation_id": (
                        "chat-known"
                    ),

                    "previous_interaction_count": (
                        120
                    ),

                    "days_since_last_interaction": (
                        1
                    ),

                    "is_group_chat": False,
                },

                "text": (
                    "Срочно подтверди пароль."
                ),
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    event = (
        build_messenger_event(
            fixture_path=fixture
        )
    )

    assert (
        event["context"][
            "previous_interaction_count"
        ]
        == 120
    )

    assert (
        "safe"
        not in event
    )

    assert (
        "risk_level"
        not in event
    )

    assert (
        "routing_risk_score"
        not in event
    )