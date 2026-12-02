# from __future__ import annotations

# import hashlib
# import json

# from datetime import datetime
# from email import policy
# from email.parser import BytesParser
# from email.utils import (
#     getaddresses,
#     parseaddr,
#     parsedate_to_datetime,
# )
# from pathlib import Path
# from typing import Any
# from uuid import (
#     NAMESPACE_URL,
#     uuid5,
# )


# SCHEMA_VERSION = "1.0"


# def _stable_uuid(
#     value: str,
# ) -> str:
#     """
#     Создаёт детерминированный UUID.

#     Один и тот же исходный объект
#     получает один и тот же event_id.

#     Это позволяет Intake API
#     обеспечивать идемпотентность
#     повторной доставки.
#     """

#     return str(
#         uuid5(
#             NAMESPACE_URL,
#             value,
#         )
#     )


# def _sha256_bytes(
#     data: bytes,
# ) -> str:
#     return hashlib.sha256(
#         data
#     ).hexdigest()


# def _extract_domain(
#     address: str,
# ) -> str | None:
#     """
#     Возвращает доменную часть
#     email-адреса.
#     """

#     normalized = (
#         address
#         .strip()
#         .lower()
#     )

#     if "@" not in normalized:
#         return None

#     local_part, domain = (
#         normalized.rsplit(
#             "@",
#             1,
#         )
#     )

#     if (
#         not local_part
#         or not domain
#     ):
#         return None

#     return domain


# def _is_external_email(
#     *,
#     address: str,
#     corporate_domain: str,
# ) -> bool | None:
#     """
#     Определяет внешний ли отправитель
#     относительно корпоративного домена.

#     Это транспортный контекст,
#     а не результат phishing-анализа.
#     """

#     domain = _extract_domain(
#         address
#     )

#     if domain is None:
#         return None

#     normalized_corporate_domain = (
#         corporate_domain
#         .strip()
#         .lower()
#         .lstrip(".")
#     )

#     if not normalized_corporate_domain:
#         return None

#     is_internal = (
#         domain
#         == normalized_corporate_domain
#         or domain.endswith(
#             "."
#             + normalized_corporate_domain
#         )
#     )

#     return not is_internal


# def _require_timezone(
#     value: datetime,
# ) -> datetime:
#     """
#     NormalizedEvent требует
#     timezone-aware occurred_at.
#     """

#     if (
#         value.tzinfo is None
#         or value.utcoffset()
#         is None
#     ):
#         raise ValueError(
#             "Дата события должна "
#             "содержать часовой пояс."
#         )

#     return value


# def _parse_email_datetime(
#     raw_date: str | None,
# ) -> datetime:
#     """
#     Получает дату из транспортного
#     заголовка Date.

#     Collector не вычисляет risk
#     и не выполняет security-анализ.
#     """

#     if not raw_date:
#         raise ValueError(
#             "EML fixture должен "
#             "содержать заголовок Date."
#         )

#     parsed = parsedate_to_datetime(
#         raw_date
#     )

#     return _require_timezone(
#         parsed
#     )


# def _email_participant(
#     address: str,
#     *,
#     corporate_domain: str,
# ) -> dict[str, Any]:
#     return {
#         "address": address,
#         "is_external": (
#             _is_external_email(
#                 address=address,
#                 corporate_domain=(
#                     corporate_domain
#                 ),
#             )
#         ),
#     }


# def build_email_event(
#     *,
#     fixture_path: Path,
#     corporate_domain: str,
#     source_system: str = (
#         "mail_collector_demo"
#     ),
# ) -> dict[str, Any]:
#     """
#     Преобразует тестовый EML
#     в NormalizedEmailEvent.

#     Collector извлекает только
#     транспортные сведения,
#     необходимые для унифицированной
#     передачи объекта.

#     Он НЕ выполняет:

#     - SPF/DKIM/DMARC-анализ;
#     - анализ текста;
#     - URL-анализ;
#     - анализ вложений;
#     - phishing classification;
#     - расчёт risk score.
#     """

#     raw_bytes = (
#         fixture_path.read_bytes()
#     )

#     message = BytesParser(
#         policy=policy.default
#     ).parsebytes(
#         raw_bytes
#     )

#     raw_message_id = (
#         message.get("Message-ID")
#         or fixture_path.name
#     )

#     event_id = _stable_uuid(
#         "email-event:"
#         + source_system
#         + ":"
#         + raw_message_id
#     )

#     file_sha256 = _sha256_bytes(
#         raw_bytes
#     )

#     artifact_id = _stable_uuid(
#         "email-artifact:"
#         + file_sha256
#     )

#     sender_address = parseaddr(
#         message.get(
#             "From",
#             "",
#         )
#     )[1]

#     if not sender_address:
#         raise ValueError(
#             f"В {fixture_path.name} "
#             "не удалось определить From."
#         )

#     recipient_headers = [
#         message.get("To", ""),
#         message.get("Cc", ""),
#     ]

#     recipient_addresses = [
#         address
#         for _, address
#         in getaddresses(
#             recipient_headers
#         )
#         if address
#     ]

#     if not recipient_addresses:
#         raise ValueError(
#             f"В {fixture_path.name} "
#             "не удалось определить "
#             "получателя."
#         )

#     occurred_at = (
#         _parse_email_datetime(
#             message.get("Date")
#         )
#     )

#     return {
#         "schema_version": (
#             SCHEMA_VERSION
#         ),

#         "event_id": event_id,

#         "channel": "email",

#         "source_system": (
#             source_system
#         ),

#         "event_type": "message",

#         "occurred_at": (
#             occurred_at.isoformat()
#         ),

#         "sender": (
#             _email_participant(
#                 sender_address,
#                 corporate_domain=(
#                     corporate_domain
#                 ),
#             )
#         ),

#         "recipients": [
#             _email_participant(
#                 address,
#                 corporate_domain=(
#                     corporate_domain
#                 ),
#             )
#             for address
#             in recipient_addresses
#         ],

#         "context": {
#             "mailbox_id": (
#                 "demo-mailbox"
#             ),
#         },

#         "payload": {
#             "format": "eml",
#         },

#         "artifacts": [
#             {
#                 "artifact_id": (
#                     artifact_id
#                 ),

#                 "type": "eml",

#                 # На данном этапе это
#                 # логическая ссылка.
#                 #
#                 # EMAIL-AUTO позднее
#                 # получит отдельный
#                 # resolver для таких refs.
#                 "ref": (
#                     "collector://email/"
#                     + fixture_path.name
#                 ),

#                 "filename": (
#                     fixture_path.name
#                 ),

#                 "content_type": (
#                     "message/rfc822"
#                 ),

#                 "sha256": (
#                     file_sha256
#                 ),

#                 "size_bytes": len(
#                     raw_bytes
#                 ),
#             }
#         ],
#     }


# def build_messenger_event(
#     *,
#     fixture_path: Path,
# ) -> dict[str, Any]:
#     """
#     Преобразует синтетическое
#     сообщение мессенджера
#     в NormalizedMessengerEvent.

#     Контекст взаимодействия
#     передаётся как вход
#     будущему Routing Service.

#     Collector не вычисляет
#     routing_risk_score.
#     """

#     raw = json.loads(
#         fixture_path.read_text(
#             encoding="utf-8"
#         )
#     )

#     required_fields = {
#         "message_id",
#         "source_system",
#         "timestamp",
#         "sender",
#         "recipients",
#         "conversation",
#         "text",
#     }

#     missing = (
#         required_fields
#         - raw.keys()
#     )

#     if missing:
#         raise ValueError(
#             "В Messenger fixture "
#             "отсутствуют поля: "
#             + ", ".join(
#                 sorted(missing)
#             )
#         )

#     timestamp = datetime.fromisoformat(
#         str(
#             raw["timestamp"]
#         ).replace(
#             "Z",
#             "+00:00",
#         )
#     )

#     _require_timezone(
#         timestamp
#     )

#     conversation = (
#         raw["conversation"]
#     )

#     event_id = _stable_uuid(
#         "messenger-event:"
#         + str(
#             raw["source_system"]
#         )
#         + ":"
#         + str(
#             raw["message_id"]
#         )
#     )

#     return {
#         "schema_version": (
#             SCHEMA_VERSION
#         ),

#         "event_id": event_id,

#         "channel": (
#             "corporate_messenger"
#         ),

#         "source_system": (
#             raw["source_system"]
#         ),

#         "event_type": "message",

#         "occurred_at": (
#             timestamp.isoformat()
#         ),

#         "sender": (
#             raw["sender"]
#         ),

#         "recipients": (
#             raw["recipients"]
#         ),

#         "context": {
#             "conversation_id": (
#                 conversation[
#                     "conversation_id"
#                 ]
#             ),

#             "previous_interaction_count": (
#                 conversation.get(
#                     "previous_interaction_count"
#                 )
#             ),

#             "days_since_last_interaction": (
#                 conversation.get(
#                     "days_since_last_interaction"
#                 )
#             ),

#             "is_group_chat": (
#                 conversation.get(
#                     "is_group_chat",
#                     False,
#                 )
#             ),
#         },

#         "payload": {
#             "format": "text",
#             "text": raw["text"],
#         },

#         "artifacts": [],
#     }

from __future__ import annotations

import hashlib
import json

from datetime import datetime
from email import policy
from email.parser import BytesParser
from email.utils import (
    getaddresses,
    parseaddr,
    parsedate_to_datetime,
)
from pathlib import Path
from typing import Any
from uuid import (
    NAMESPACE_URL,
    uuid5,
)


SCHEMA_VERSION = "1.0"


ALLOWED_MESSENGER_ARTIFACT_TYPES = {
    "pdf",
    "docx",
    "xlsx",
    "other",
}


def _stable_uuid(
    value: str,
) -> str:
    """
    Создаёт детерминированный UUID.

    Один и тот же исходный объект
    получает один и тот же идентификатор.
    """

    return str(
        uuid5(
            NAMESPACE_URL,
            value,
        )
    )


def _sha256_bytes(
    data: bytes,
) -> str:
    return hashlib.sha256(
        data
    ).hexdigest()


def _extract_domain(
    address: str,
) -> str | None:
    """
    Возвращает доменную часть
    email-адреса.
    """

    normalized = (
        address
        .strip()
        .lower()
    )

    if "@" not in normalized:
        return None

    local_part, domain = (
        normalized.rsplit(
            "@",
            1,
        )
    )

    if (
        not local_part
        or not domain
    ):
        return None

    return domain


def _is_external_email(
    *,
    address: str,
    corporate_domain: str,
) -> bool | None:
    """
    Определяет внешний ли отправитель
    относительно корпоративного домена.

    Это transport context,
    а не phishing verdict.
    """

    domain = _extract_domain(
        address
    )

    if domain is None:
        return None

    normalized_corporate_domain = (
        corporate_domain
        .strip()
        .lower()
        .lstrip(".")
    )

    if not normalized_corporate_domain:
        return None

    is_internal = (
        domain
        == normalized_corporate_domain
        or domain.endswith(
            "."
            + normalized_corporate_domain
        )
    )

    return not is_internal


def _require_timezone(
    value: datetime,
) -> datetime:
    """
    NormalizedEvent требует
    timezone-aware occurred_at.
    """

    if (
        value.tzinfo is None
        or value.utcoffset()
        is None
    ):
        raise ValueError(
            "Дата события должна "
            "содержать часовой пояс."
        )

    return value


def _parse_email_datetime(
    raw_date: str | None,
) -> datetime:
    """
    Получает дату из транспортного
    заголовка Date.
    """

    if not raw_date:
        raise ValueError(
            "EML fixture должен "
            "содержать заголовок Date."
        )

    parsed = parsedate_to_datetime(
        raw_date
    )

    return _require_timezone(
        parsed
    )


def _email_participant(
    address: str,
    *,
    corporate_domain: str,
) -> dict[str, Any]:

    return {
        "address": address,

        "is_external": (
            _is_external_email(
                address=address,

                corporate_domain=(
                    corporate_domain
                ),
            )
        ),
    }


def build_email_event(
    *,
    fixture_path: Path,
    corporate_domain: str,
    source_system: str = (
        "mail_collector_demo"
    ),
) -> dict[str, Any]:
    """
    Преобразует synthetic EML
    в NormalizedEmailEvent.

    Collector извлекает только
    транспортные данные.

    Security-анализ содержимого
    выполняет Analysis Module.
    """

    raw_bytes = (
        fixture_path.read_bytes()
    )

    message = BytesParser(
        policy=policy.default
    ).parsebytes(
        raw_bytes
    )

    raw_message_id = (
        message.get(
            "Message-ID"
        )
        or fixture_path.name
    )

    event_id = _stable_uuid(
        "email-event:"
        + source_system
        + ":"
        + raw_message_id
    )

    file_sha256 = (
        _sha256_bytes(
            raw_bytes
        )
    )

    artifact_id = _stable_uuid(
        "email-artifact:"
        + file_sha256
    )

    sender_address = parseaddr(
        message.get(
            "From",
            "",
        )
    )[1]

    if not sender_address:

        raise ValueError(
            f"В {fixture_path.name} "
            "не удалось определить From."
        )

    recipient_headers = [
        message.get(
            "To",
            "",
        ),
        message.get(
            "Cc",
            "",
        ),
    ]

    recipient_addresses = [
        address
        for _, address
        in getaddresses(
            recipient_headers
        )
        if address
    ]

    if not recipient_addresses:

        raise ValueError(
            f"В {fixture_path.name} "
            "не удалось определить "
            "получателя."
        )

    occurred_at = (
        _parse_email_datetime(
            message.get(
                "Date"
            )
        )
    )

    return {
        "schema_version": (
            SCHEMA_VERSION
        ),

        "event_id": event_id,

        "channel": "email",

        "source_system": (
            source_system
        ),

        "event_type": (
            "message"
        ),

        "occurred_at": (
            occurred_at.isoformat()
        ),

        "sender": (
            _email_participant(
                sender_address,

                corporate_domain=(
                    corporate_domain
                ),
            )
        ),

        "recipients": [
            _email_participant(
                address,

                corporate_domain=(
                    corporate_domain
                ),
            )
            for address
            in recipient_addresses
        ],

        "context": {
            "mailbox_id": (
                "demo-mailbox"
            ),
        },

        "payload": {
            "format": "eml",
        },

        "artifacts": [
            {
                "artifact_id": (
                    artifact_id
                ),

                "type": "eml",

                "ref": (
                    "collector://email/"
                    + fixture_path.name
                ),

                "filename": (
                    fixture_path.name
                ),

                "content_type": (
                    "message/rfc822"
                ),

                "sha256": (
                    file_sha256
                ),

                "size_bytes": len(
                    raw_bytes
                ),
            }
        ],
    }


def _resolve_messenger_fixture_artifact(
    *,
    fixture_path: Path,
    filename: str,
) -> Path:
    """
    Разрешает файл-вложение,
    расположенный рядом
    с Messenger fixture.

    Path traversal запрещён.
    """

    normalized_filename = (
        filename.strip()
    )

    if not normalized_filename:
        raise ValueError(
            "Имя Messenger attachment "
            "не может быть пустым."
        )

    supplied_path = Path(
        normalized_filename
    )

    if (
        supplied_path.is_absolute()
        or supplied_path.name
        != normalized_filename
    ):
        raise ValueError(
            "Messenger attachment должен "
            "ссылаться на локальный файл "
            "из каталога fixtures/messenger."
        )

    fixture_directory = (
        fixture_path
        .resolve()
        .parent
    )

    candidate = (
        fixture_directory
        / normalized_filename
    ).resolve()

    if (
        candidate.parent
        != fixture_directory
    ):
        raise ValueError(
            "Недопустимый путь "
            "Messenger attachment."
        )

    if not candidate.is_file():
        raise ValueError(
            "Messenger attachment "
            "не найден: "
            + normalized_filename
        )

    return candidate


def _build_messenger_artifacts(
    *,
    fixture_path: Path,
    attachments: object,
) -> list[dict[str, Any]]:
    """
    Преобразует transport attachment
    из synthetic fixture
    в ArtifactReference.

    Collector:

    - читает файл;
    - считает SHA-256;
    - сообщает размер;
    - формирует opaque ref.

    Collector НЕ анализирует PDF.
    """

    if attachments is None:
        return []

    if not isinstance(
        attachments,
        list,
    ):
        raise ValueError(
            "Поле attachments должно "
            "быть списком."
        )

    results: list[
        dict[str, Any]
    ] = []

    for index, item in enumerate(
        attachments
    ):

        if not isinstance(
            item,
            dict,
        ):
            raise ValueError(
                "Каждый Messenger attachment "
                "должен быть объектом."
            )

        filename = str(
            item.get(
                "filename",
                "",
            )
        ).strip()

        artifact_type = str(
            item.get(
                "type",
                "other",
            )
        ).strip().lower()

        if (
            artifact_type
            not in
            ALLOWED_MESSENGER_ARTIFACT_TYPES
        ):
            raise ValueError(
                "Неподдерживаемый тип "
                "Messenger attachment: "
                + artifact_type
            )

        attachment_path = (
            _resolve_messenger_fixture_artifact(
                fixture_path=fixture_path,
                filename=filename,
            )
        )

        raw_bytes = (
            attachment_path
            .read_bytes()
        )

        file_sha256 = (
            _sha256_bytes(
                raw_bytes
            )
        )

        artifact_id = _stable_uuid(
            "messenger-artifact:"
            + file_sha256
        )

        content_type = (
            item.get(
                "content_type"
            )
        )

        if content_type is not None:
            content_type = str(
                content_type
            ).strip() or None

        results.append(
            {
                "artifact_id": (
                    artifact_id
                ),

                "type": (
                    artifact_type
                ),

                "ref": (
                    "collector://messenger/"
                    + attachment_path.name
                ),

                "filename": (
                    attachment_path.name
                ),

                "content_type": (
                    content_type
                ),

                "sha256": (
                    file_sha256
                ),

                "size_bytes": len(
                    raw_bytes
                ),
            }
        )

    return results


def build_messenger_event(
    *,
    fixture_path: Path,
) -> dict[str, Any]:
    """
    Преобразует synthetic Messenger
    fixture в NormalizedMessengerEvent.

    Collector выполняет только
    source/transport normalization.

    Он НЕ вычисляет:

    - routing_risk_score;
    - phishing risk;
    - NLP verdict;
    - File/PDF risk.
    """

    raw = json.loads(
        fixture_path.read_text(
            encoding="utf-8"
        )
    )

    required_fields = {
        "message_id",
        "source_system",
        "timestamp",
        "sender",
        "recipients",
        "conversation",
    }

    missing = (
        required_fields
        - raw.keys()
    )

    if missing:

        raise ValueError(
            "В Messenger fixture "
            "отсутствуют поля: "
            + ", ".join(
                sorted(
                    missing
                )
            )
        )

    timestamp = (
        datetime.fromisoformat(
            str(
                raw[
                    "timestamp"
                ]
            ).replace(
                "Z",
                "+00:00",
            )
        )
    )

    _require_timezone(
        timestamp
    )

    conversation = (
        raw[
            "conversation"
        ]
    )

    event_id = _stable_uuid(
        "messenger-event:"
        + str(
            raw[
                "source_system"
            ]
        )
        + ":"
        + str(
            raw[
                "message_id"
            ]
        )
    )

    text_value = (
        raw.get(
            "text"
        )
    )

    if text_value is not None:

        text_value = (
            str(
                text_value
            )
            .strip()
        )

        if not text_value:
            text_value = None

    artifacts = (
        _build_messenger_artifacts(
            fixture_path=(
                fixture_path
            ),

            attachments=(
                raw.get(
                    "attachments",
                    []
                )
            ),
        )
    )

    if (
        text_value is None
        and not artifacts
    ):
        raise ValueError(
            "Messenger fixture должен "
            "содержать текст или "
            "хотя бы одно вложение."
        )

    return {
        "schema_version": (
            SCHEMA_VERSION
        ),

        "event_id": (
            event_id
        ),

        "channel": (
            "corporate_messenger"
        ),

        "source_system": (
            raw[
                "source_system"
            ]
        ),

        "event_type": (
            "message"
        ),

        "occurred_at": (
            timestamp
            .isoformat()
        ),

        "sender": (
            raw[
                "sender"
            ]
        ),

        "recipients": (
            raw[
                "recipients"
            ]
        ),

        "context": {
            "conversation_id": (
                conversation[
                    "conversation_id"
                ]
            ),

            "previous_interaction_count": (
                conversation.get(
                    "previous_interaction_count"
                )
            ),

            "days_since_last_interaction": (
                conversation.get(
                    "days_since_last_interaction"
                )
            ),

            "is_group_chat": (
                conversation.get(
                    "is_group_chat",
                    False,
                )
            ),
        },

        "payload": {
            "format": "text",
            "text": (
                text_value
            ),
        },

        "artifacts": (
            artifacts
        ),
    }