from __future__ import annotations

import json

from pathlib import Path
from uuid import (
    NAMESPACE_URL,
    uuid5,
)


PROJECT_ROOT = (
    Path(__file__)
    .resolve()
    .parents[1]
)


FIXTURE_DIR = (
    PROJECT_ROOT
    / "collector_stub"
    / "fixtures"
    / "messenger"
)


SOURCE_SYSTEM = (
    "messenger_demo"
)


def stable_event_id(
    message_id: str,
) -> str:

    return str(
        uuid5(
            NAMESPACE_URL,

            (
                "messenger-event:"
                + SOURCE_SYSTEM
                + ":"
                + message_id
            ),
        )
    )


def write_fixture(
    *,
    filename: str,
    payload: dict,
) -> None:

    path = (
        FIXTURE_DIR
        / filename
    )

    path.write_text(
        (
            json.dumps(
                payload,
                ensure_ascii=False,
                indent=2,
            )
            + "\n"
        ),
        encoding="utf-8",
    )

    print(
        f"Created: {path}"
    )

    print(
        "Event ID: "
        + stable_event_id(
            payload[
                "message_id"
            ]
        )
    )

    print()


def build_low_fixture() -> dict:
    """
    Routing запускается за счёт
    external sender.

    Сам текст взят из уже существующего
    regression case Text Analyzer,
    где подтверждён LOW.
    """

    return {
        "message_id": (
            "msg-decision-text-low-001"
        ),

        "source_system": (
            SOURCE_SYSTEM
        ),

        "timestamp": (
            "2026-09-28T20:30:00+03:00"
        ),

        "sender": {
            "id": (
                "external-user-001"
            ),

            "is_external": True,
        },

        "recipients": [
            {
                "id": (
                    "employee-088"
                ),
            }
        ],

        "conversation": {
            "conversation_id": (
                "chat-decision-low-001"
            ),

            "previous_interaction_count": 10,

            "days_since_last_interaction": 1,

            "is_group_chat": False,
        },

        "text": (
            "Здравствуйте. Напоминаю, "
            "что встреча по проекту "
            "состоится завтра в 11:00."
        ),

        "attachments": [],
    }


def build_medium_fixture() -> dict:
    """
    Первый контакт даёт Routing = 30.

    Используем уже проверенный ранее
    сценарий, который у нас живьём
    получал Text Fast = 47 MEDIUM.
    """

    return {
        "message_id": (
            "msg-decision-text-medium-001"
        ),

        "source_system": (
            SOURCE_SYSTEM
        ),

        "timestamp": (
            "2026-09-28T20:31:00+03:00"
        ),

        "sender": {
            "id": (
                "employee-new-304"
            ),

            "is_external": False,
        },

        "recipients": [
            {
                "id": (
                    "employee-088"
                ),
            }
        ],

        "conversation": {
            "conversation_id": (
                "chat-decision-medium-001"
            ),

            "previous_interaction_count": 0,

            "days_since_last_interaction": None,

            "is_group_chat": False,
        },

        "text": (
            "Здравствуйте. "
            "Я новый сотрудник отдела кадров. "
            "Завтра в 12:00 нужно подойти "
            "в кабинет 304."
        ),

        "attachments": [],
    }


def build_high_fixture() -> dict:
    """
    Сообщение гарантированно содержит
    несколько сильных эвристических
    признаков Text Analyzer.

    Оно должно получить HIGH
    независимо от результата NLP.
    """

    return {
        "message_id": (
            "msg-decision-text-high-001"
        ),

        "source_system": (
            SOURCE_SYSTEM
        ),

        "timestamp": (
            "2026-09-28T20:32:00+03:00"
        ),

        "sender": {
            "id": (
                "employee-142"
            ),

            "is_external": False,
        },

        "recipients": [
            {
                "id": (
                    "employee-088"
                ),
            }
        ],

        "conversation": {
            "conversation_id": (
                "chat-decision-high-001"
            ),

            "previous_interaction_count": 84,

            "days_since_last_interaction": 1,

            "is_group_chat": False,
        },

        "text": (
            "Срочно! "
            "Ваша учётная запись будет заблокирована. "
            "Немедленно сообщите код из СМС "
            "службе безопасности."
        ),

        "attachments": [],
    }


def main() -> None:

    FIXTURE_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    write_fixture(
        filename=(
            "decision_text_low.json"
        ),

        payload=(
            build_low_fixture()
        ),
    )

    write_fixture(
        filename=(
            "decision_text_medium.json"
        ),

        payload=(
            build_medium_fixture()
        ),
    )

    write_fixture(
        filename=(
            "decision_text_high.json"
        ),

        payload=(
            build_high_fixture()
        ),
    )

    print(
        "Decision Policy Messenger "
        "fixtures created."
    )


if __name__ == "__main__":
    main()