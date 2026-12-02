from __future__ import annotations

import json

from datetime import (
    datetime,
    timedelta,
    timezone,
)
from email import policy
from email.parser import BytesParser
from email.utils import format_datetime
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

EMAIL_DIR = (
    PROJECT_ROOT
    / "collector_stub"
    / "fixtures"
    / "email"
)

MESSENGER_DIR = (
    PROJECT_ROOT
    / "collector_stub"
    / "fixtures"
    / "messenger"
)


EMAIL_SOURCE_SYSTEM = (
    "mail_collector_demo"
)

MESSENGER_SOURCE_SYSTEM = (
    "messenger_demo"
)


def stable_uuid(
    value: str,
) -> str:
    return str(
        uuid5(
            NAMESPACE_URL,
            value,
        )
    )


def email_event_id(
    message_id: str,
) -> str:
    return stable_uuid(
        "email-event:"
        + EMAIL_SOURCE_SYSTEM
        + ":"
        + message_id
    )


def messenger_event_id(
    message_id: str,
) -> str:
    return stable_uuid(
        "messenger-event:"
        + MESSENGER_SOURCE_SYSTEM
        + ":"
        + message_id
    )


def clone_email_fixture(
    *,
    source_name: str,
    target_name: str,
    message_id: str,
    event_time: datetime,
) -> None:

    source_path = (
        EMAIL_DIR
        / source_name
    )

    target_path = (
        EMAIL_DIR
        / target_name
    )

    if not source_path.is_file():
        raise FileNotFoundError(
            f"Не найден исходный fixture: "
            f"{source_path}"
        )

    message = BytesParser(
        policy=policy.default
    ).parsebytes(
        source_path.read_bytes()
    )

    if message.get(
        "Message-ID"
    ):
        message.replace_header(
            "Message-ID",
            message_id,
        )
    else:
        message[
            "Message-ID"
        ] = message_id

    formatted_date = (
        format_datetime(
            event_time
        )
    )

    if message.get(
        "Date"
    ):
        message.replace_header(
            "Date",
            formatted_date,
        )
    else:
        message[
            "Date"
        ] = formatted_date

    target_path.write_bytes(
        message.as_bytes(
            policy=policy.default
        )
    )

    print(
        f"[EMAIL] {target_name}"
    )

    print(
        "  Event ID: "
        + email_event_id(
            message_id
        )
    )

    print()


def write_messenger_fixture(
    *,
    target_name: str,
    payload: dict,
) -> None:

    target_path = (
        MESSENGER_DIR
        / target_name
    )

    target_path.write_text(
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
        f"[MESSENGER] {target_name}"
    )

    print(
        "  Event ID: "
        + messenger_event_id(
            payload[
                "message_id"
            ]
        )
    )

    print()


def create_email_fixtures() -> None:

    tz = timezone(
        timedelta(
            hours=3
        )
    )

    clone_email_fixture(
        source_name=(
            "legitimate_001.eml"
        ),

        target_name=(
            "decision_email_low.eml"
        ),

        message_id=(
            "<decision-email-low-001"
            "@company.test>"
        ),

        event_time=datetime(
            2026,
            9,
            28,
            21,
            20,
            tzinfo=tz,
        ),
    )

    clone_email_fixture(
        source_name=(
            "suspicious_001.eml"
        ),

        target_name=(
            "decision_email_high.eml"
        ),

        message_id=(
            "<decision-email-high-001"
            "@account-check.example.test>"
        ),

        event_time=datetime(
            2026,
            9,
            28,
            21,
            21,
            tzinfo=tz,
        ),
    )

    clone_email_fixture(
        source_name=(
            "legitimate_with_multiple_attachments.eml"
        ),

        target_name=(
            "decision_email_attachments.eml"
        ),

        message_id=(
            "<decision-email-attachments-001"
            "@company.test>"
        ),

        event_time=datetime(
            2026,
            9,
            28,
            21,
            22,
            tzinfo=tz,
        ),
    )


def create_messenger_fixtures() -> None:

    # -----------------------------------------
    # LOW
    #
    # External sender даёт Routing = 30,
    # но сам текст — известный benign case.
    # -----------------------------------------

    write_messenger_fixture(
        target_name=(
            "decision_messenger_low.json"
        ),

        payload={
            "message_id": (
                "msg-decision-live-low-001"
            ),

            "source_system": (
                MESSENGER_SOURCE_SYSTEM
            ),

            "timestamp": (
                "2026-09-28T21:23:00+03:00"
            ),

            "sender": {
                "id": (
                    "external-partner-001"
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
                    "chat-decision-live-low"
                ),

                "previous_interaction_count": 20,

                "days_since_last_interaction": 1,

                "is_group_chat": False,
            },

            "text": (
                "Здравствуйте. Напоминаю, "
                "что встреча по проекту "
                "состоится завтра в 11:00."
            ),

            "attachments": [],
        },
    )

    # -----------------------------------------
    # MEDIUM
    #
    # Это свежая версия уже живьём
    # проверенного first-contact scenario.
    # -----------------------------------------

    write_messenger_fixture(
        target_name=(
            "decision_messenger_medium.json"
        ),

        payload={
            "message_id": (
                "msg-decision-live-medium-001"
            ),

            "source_system": (
                MESSENGER_SOURCE_SYSTEM
            ),

            "timestamp": (
                "2026-09-28T21:24:00+03:00"
            ),

            "sender": {
                "id": (
                    "employee-912"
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
                    "chat-decision-live-medium"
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
        },
    )

    # -----------------------------------------
    # HIGH
    #
    # Этот текст уже используется
    # regression-тестом Text Analyzer
    # как гарантированный HIGH case.
    # -----------------------------------------

    write_messenger_fixture(
        target_name=(
            "decision_messenger_high.json"
        ),

        payload={
            "message_id": (
                "msg-decision-live-high-001"
            ),

            "source_system": (
                MESSENGER_SOURCE_SYSTEM
            ),

            "timestamp": (
                "2026-09-28T21:25:00+03:00"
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
                    "chat-decision-live-high"
                ),

                "previous_interaction_count": 84,

                "days_since_last_interaction": 1,

                "is_group_chat": False,
            },

            "text": (
                "Срочно! "
                "Ваша учётная запись будет "
                "заблокирована. "
                "Немедленно сообщите код из СМС "
                "службе безопасности."
            ),

            "attachments": [],
        },
    )

    # -----------------------------------------
    # PDF + Auto Deep + Decision
    #
    # Повторно подтверждаем уже реализованный
    # Fast -> Auto Deep -> Decision flow.
    # -----------------------------------------

    pdf_path = (
        MESSENGER_DIR
        / "auto_deep_medium.pdf"
    )

    if pdf_path.is_file():

        write_messenger_fixture(
            target_name=(
                "decision_messenger_pdf.json"
            ),

            payload={
                "message_id": (
                    "msg-decision-live-pdf-001"
                ),

                "source_system": (
                    MESSENGER_SOURCE_SYSTEM
                ),

                "timestamp": (
                    "2026-09-28T21:26:00+03:00"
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
                        "chat-decision-live-pdf"
                    ),

                    "previous_interaction_count": 84,

                    "days_since_last_interaction": 1,

                    "is_group_chat": False,
                },

                "text": (
                    "Привет, посмотри, пожалуйста, "
                    "документ во вложении."
                ),

                "attachments": [
                    {
                        "filename": (
                            "auto_deep_medium.pdf"
                        ),

                        "type": "pdf",

                        "content_type": (
                            "application/pdf"
                        ),
                    }
                ],
            },
        )

    else:

        print(
            "[SKIP] decision_messenger_pdf.json"
        )

        print(
            "  auto_deep_medium.pdf не найден."
        )

        print()


def main() -> None:

    EMAIL_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    MESSENGER_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    create_email_fixtures()

    create_messenger_fixtures()

    print(
        "Live Decision Policy fixtures created."
    )


if __name__ == "__main__":
    main()