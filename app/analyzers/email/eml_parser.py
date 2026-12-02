from __future__ import annotations

import hashlib
import re
import unicodedata

from email import policy
from email.message import Message
from email.parser import BytesParser
from email.utils import getaddresses
from pathlib import Path

from app.analyzers.email.html_parser import (
    extract_text_and_links_from_html,
)
from app.analyzers.email.schemas import (
    EmailAttachmentInfo,
    EmailAuthenticationSummary,
    ParsedEmailAddress,
    ParsedEmailMessage,
)
from dataclasses import dataclass

MAX_EML_SIZE_BYTES = (
    15
    * 1024
    * 1024
)

MAX_BODY_TEXT_LENGTH = 100_000


AUTH_RESULT_VALUES = (
    "pass",
    "fail",
    "softfail",
    "neutral",
    "none",
    "temperror",
    "permerror",
    "policy",
)


class EmlParsingError(
    ValueError
):
    """
    Ошибка безопасного разбора EML.
    """

@dataclass(
    frozen=True,
    slots=True,
)
class EmailAttachmentPayload:
    """
    Временное представление вложения
    во время анализа EML.

    payload существует только в памяти
    текущего анализа и не предназначен
    для сохранения в БД.
    """

    info: EmailAttachmentInfo

    payload: bytes

def normalize_header_value(
    value: object | None,
) -> str:
    """
    Безопасно преобразует значение
    почтового заголовка в строку.
    """

    if value is None:
        return ""

    return (
        str(value)
        .replace(
            "\r",
            " ",
        )
        .replace(
            "\n",
            " ",
        )
        .strip()
    )


def extract_domain_from_address(
    address: str,
) -> str | None:
    """
    Возвращает нормализованный домен
    email-адреса.
    """

    prepared = (
        address
        .strip()
        .lower()
    )

    if (
        "@"
        not in prepared
    ):
        return None

    domain = (
        prepared
        .rsplit(
            "@",
            maxsplit=1,
        )[1]
        .rstrip(".")
    )

    if not domain:
        return None

    try:
        return (
            domain
            .encode("idna")
            .decode("ascii")
            .lower()
        )

    except UnicodeError:
        return domain


def parse_address_headers(
    values: list[str],
) -> list[
    ParsedEmailAddress
]:
    """
    Разбирает почтовые адреса
    стандартными средствами Python.
    """

    parsed: list[
        ParsedEmailAddress
    ] = []

    seen: set[
        tuple[str, str]
    ] = set()

    for (
        display_name,
        address,
    ) in getaddresses(
        values
    ):
        prepared_address = (
            address
            .strip()
        )

        if not prepared_address:
            continue

        prepared_name = (
            display_name.strip()
            or None
        )

        key = (
            (
                prepared_name
                or ""
            ).casefold(),
            prepared_address.casefold(),
        )

        if key in seen:
            continue

        seen.add(
            key
        )

        parsed.append(
            ParsedEmailAddress(
                display_name=(
                    prepared_name
                ),
                address=(
                    prepared_address
                ),
                domain=(
                    extract_domain_from_address(
                        prepared_address
                    )
                ),
            )
        )

    return parsed


def get_header_values(
    message: Message,
    header_name: str,
) -> list[str]:
    """
    Возвращает все значения
    указанного заголовка.
    """

    return [
        normalize_header_value(
            value
        )
        for value
        in message.get_all(
            header_name,
            [],
        )
        if normalize_header_value(
            value
        )
    ]


def get_part_bytes(
    part: Message,
) -> bytes:
    """
    Получает байты MIME-части
    без выполнения содержимого.
    """

    try:
        decoded = part.get_payload(
            decode=True
        )

    except Exception:
        decoded = None

    if isinstance(
        decoded,
        bytes,
    ):
        return decoded

    try:
        return part.as_bytes(
            policy=policy.default
        )

    except Exception:
        return b""


def normalize_filename(
    filename: str | None,
) -> tuple[
    str | None,
    str,
    str | None,
]:
    """
    Создаёт безопасное отображаемое
    имя вложения.

    Даже если в EML встречается:
    ../../payload.exe

    безопасное имя будет:
    payload.exe
    """

    if filename is None:
        return (
            None,
            "attachment",
            None,
        )

    original = unicodedata.normalize(
        "NFKC",
        str(filename),
    ).strip()

    original = re.sub(
        r"[\x00-\x1f\x7f]",
        "",
        original,
    )

    safe_filename = (
        original
        .replace(
            "\\",
            "/",
        )
        .rsplit(
            "/",
            maxsplit=1,
        )[-1]
        .strip()
    )

    if not safe_filename:
        safe_filename = (
            "attachment"
        )

    suffix = Path(
        safe_filename
    ).suffix.lower()

    extension = (
        suffix[1:]
        if suffix
        else None
    )

    return (
        original or None,
        safe_filename,
        extension,
    )


def extract_auth_result_values(
    *,
    headers: list[str],
    mechanism: str,
) -> list[str]:
    """
    Извлекает значения вида:

    spf=pass
    dkim=fail
    dmarc=pass
    """

    allowed_values = (
        "|".join(
            AUTH_RESULT_VALUES
        )
    )

    pattern = re.compile(
        rf"\b{re.escape(mechanism)}"
        rf"\s*=\s*"
        rf"({allowed_values})\b",
        flags=re.IGNORECASE,
    )

    results: list[str] = []

    seen: set[str] = set()

    for header in headers:
        for match in (
            pattern.finditer(
                header
            )
        ):
            value = (
                match.group(1)
                .lower()
            )

            if value in seen:
                continue

            seen.add(
                value
            )

            results.append(
                value
            )

    return results


def extract_authentication_summary(
    message: Message,
) -> EmailAuthenticationSummary:
    """
    Читает Authentication-Results
    и Received-SPF.

    Важно:
    мы доверяем им только как данным,
    присутствующим в самом EML.
    """

    authentication_headers = (
        get_header_values(
            message,
            "Authentication-Results",
        )
    )

    received_spf_headers = (
        get_header_values(
            message,
            "Received-SPF",
        )
    )

    combined_spf_headers = [
        *authentication_headers,
        *received_spf_headers,
    ]

    return EmailAuthenticationSummary(
        spf_results=(
            extract_auth_result_values(
                headers=(
                    combined_spf_headers
                ),
                mechanism="spf",
            )
        ),
        dkim_results=(
            extract_auth_result_values(
                headers=(
                    authentication_headers
                ),
                mechanism="dkim",
            )
        ),
        dmarc_results=(
            extract_auth_result_values(
                headers=(
                    authentication_headers
                ),
                mechanism="dmarc",
            )
        ),
        authentication_results_headers=(
            authentication_headers
        ),
        received_spf_headers=(
            received_spf_headers
        ),
    )


def extract_text_content(
    part: Message,
) -> str:
    """
    Безопасно получает текст
    одной MIME-части.
    """

    try:
        content = (
            part.get_content()
        )

    except Exception:
        raw_bytes = (
            get_part_bytes(
                part
            )
        )

        charset = (
            part.get_content_charset()
            or "utf-8"
        )

        try:
            content = (
                raw_bytes.decode(
                    charset,
                    errors="replace",
                )
            )

        except LookupError:
            content = (
                raw_bytes.decode(
                    "utf-8",
                    errors="replace",
                )
            )

    if isinstance(
        content,
        bytes,
    ):
        return content.decode(
            "utf-8",
            errors="replace",
        )

    return str(
        content
    )


def collect_body_and_links(
    message: Message,
) -> tuple[
    str,
    bool,
    bool,
    bool,
    list[str],
]:
    """
    Извлекает:

    - text/plain;
    - видимый текст HTML;
    - настоящие href;
    - признак усечения текста.
    """

    plain_parts: list[str] = []

    html_visible_parts: list[str] = []

    html_links: list[str] = []

    has_plain_text = False
    has_html = False

    for part in message.walk():
        if part.is_multipart():
            continue

        filename = (
            part.get_filename()
        )

        disposition = (
            part.get_content_disposition()
        )

        # MIME-часть с attachment
        # не должна попадать в тело письма.
        if (
            disposition == "attachment"
            or filename is not None
        ):
            continue

        content_type = (
            part.get_content_type()
            .lower()
        )

        if content_type == "text/plain":
            has_plain_text = True

            text = (
                extract_text_content(
                    part
                )
                .strip()
            )

            if text:
                plain_parts.append(
                    text
                )

        elif content_type == "text/html":
            has_html = True

            html = (
                extract_text_content(
                    part
                )
            )

            (
                visible_text,
                links,
            ) = (
                extract_text_and_links_from_html(
                    html
                )
            )

            if visible_text:
                html_visible_parts.append(
                    visible_text
                )

            html_links.extend(
                links
            )

    # text/plain предпочтительнее,
    # поскольку это явная текстовая
    # версия сообщения.
    if plain_parts:
        body_text = "\n\n".join(
            plain_parts
        )

    else:
        body_text = "\n\n".join(
            html_visible_parts
        )

    body_text = body_text.strip()

    body_truncated = (
        len(body_text)
        > MAX_BODY_TEXT_LENGTH
    )

    if body_truncated:
        body_text = body_text[
            :MAX_BODY_TEXT_LENGTH
        ]

    unique_links: list[str] = []

    seen_links: set[str] = set()

    for link in html_links:
        prepared = (
            link.strip()
        )

        if (
            not prepared
            or prepared in seen_links
        ):
            continue

        seen_links.add(
            prepared
        )

        unique_links.append(
            prepared
        )

    return (
        body_text,
        has_plain_text,
        has_html,
        body_truncated,
        unique_links,
    )


def extract_attachment_payloads(
    message: Message,
) -> list[
    EmailAttachmentPayload
]:
    """
    Извлекает вложения во временную
    память для последующего статического
    анализа.

    Содержимое не запускается
    и не сохраняется на диск.
    """

    attachments: list[
        EmailAttachmentPayload
    ] = []

    for part in message.walk():
        if part.is_multipart():
            continue

        filename = part.get_filename()

        disposition = (
            part.get_content_disposition()
        )

        is_attachment = (
            disposition == "attachment"
            or filename is not None
        )

        if not is_attachment:
            continue

        payload = get_part_bytes(
            part
        )

        (
            original_filename,
            safe_filename,
            extension,
        ) = normalize_filename(
            filename
        )

        info = EmailAttachmentInfo(
            filename=(
                original_filename
            ),

            safe_filename=(
                safe_filename
            ),

            extension=(
                extension
            ),

            content_type=(
                part
                .get_content_type()
                .lower()
            ),

            content_disposition=(
                disposition
            ),

            size_bytes=len(
                payload
            ),

            sha256=(
                hashlib
                .sha256(
                    payload
                )
                .hexdigest()
            ),
        )

        attachments.append(
            EmailAttachmentPayload(
                info=info,
                payload=payload,
            )
        )

    return attachments


def extract_attachments(
    message: Message,
) -> list[
    EmailAttachmentInfo
]:
    """
    Возвращает только безопасные
    метаданные вложений.
    """

    return [
        item.info
        for item
        in extract_attachment_payloads(
            message
        )
    ]


def parse_eml_bytes(
    raw_eml: bytes,
) -> ParsedEmailMessage:
    """
    Безопасно разбирает содержимое
    одного EML-файла.
    """

    if not isinstance(
        raw_eml,
        bytes,
    ):
        raise EmlParsingError(
            "EML должен быть передан "
            "в бинарном виде."
        )

    if not raw_eml:
        raise EmlParsingError(
            "EML-файл пуст."
        )

    if (
        len(raw_eml)
        > MAX_EML_SIZE_BYTES
    ):
        max_megabytes = (
            MAX_EML_SIZE_BYTES
            // 1024
            // 1024
        )

        raise EmlParsingError(
            "EML-файл слишком большой. "
            f"Максимальный размер: "
            f"{max_megabytes} МБ."
        )

    try:
        message = BytesParser(
            policy=policy.default
        ).parsebytes(
            raw_eml
        )

    except Exception as error:
        raise EmlParsingError(
            "Не удалось разобрать "
            "структуру EML-файла."
        ) from error

    subject = normalize_header_value(
        message.get(
            "Subject"
        )
    )

    from_addresses = (
        parse_address_headers(
            get_header_values(
                message,
                "From",
            )
        )
    )

    to_addresses = (
        parse_address_headers(
            get_header_values(
                message,
                "To",
            )
        )
    )

    cc_addresses = (
        parse_address_headers(
            get_header_values(
                message,
                "Cc",
            )
        )
    )

    reply_to_addresses = (
        parse_address_headers(
            get_header_values(
                message,
                "Reply-To",
            )
        )
    )

    return_path_addresses = (
        parse_address_headers(
            get_header_values(
                message,
                "Return-Path",
            )
        )
    )

    message_id = (
        normalize_header_value(
            message.get(
                "Message-ID"
            )
        )
        or None
    )

    date_header = (
        normalize_header_value(
            message.get(
                "Date"
            )
        )
        or None
    )

    (
        body_text,
        has_plain_text,
        has_html,
        body_truncated,
        html_links,
    ) = collect_body_and_links(
        message
    )

    attachments = (
        extract_attachments(
            message
        )
    )

    authentication = (
        extract_authentication_summary(
            message
        )
    )

    received_header_count = len(
        message.get_all(
            "Received",
            [],
        )
    )

    return ParsedEmailMessage(
        subject=subject,
        from_addresses=(
            from_addresses
        ),
        to_addresses=(
            to_addresses
        ),
        cc_addresses=(
            cc_addresses
        ),
        reply_to_addresses=(
            reply_to_addresses
        ),
        return_path_addresses=(
            return_path_addresses
        ),
        message_id=message_id,
        date_header=date_header,
        body_text=body_text,
        has_plain_text=(
            has_plain_text
        ),
        has_html=has_html,
        body_truncated=(
            body_truncated
        ),
        html_links=(
            html_links
        ),
        authentication=(
            authentication
        ),
        received_header_count=(
            received_header_count
        ),
        attachment_count=len(
            attachments
        ),
        attachments=attachments,
        parser_version=(
            "eml-parser-1.0"
        ),
    )

def parse_eml_attachment_payloads(
    raw_eml: bytes,
) -> list[
    EmailAttachmentPayload
]:
    """
    Получает бинарное содержимое вложений
    исключительно для текущего анализа.

    Результат не предназначен
    для сериализации или хранения.
    """

    if not isinstance(
        raw_eml,
        bytes,
    ):
        raise EmlParsingError(
            "EML должен быть передан "
            "в бинарном виде."
        )

    if not raw_eml:
        raise EmlParsingError(
            "EML-файл пуст."
        )

    if (
        len(raw_eml)
        > MAX_EML_SIZE_BYTES
    ):
        max_megabytes = (
            MAX_EML_SIZE_BYTES
            // 1024
            // 1024
        )

        raise EmlParsingError(
            "EML-файл слишком большой. "
            f"Максимальный размер: "
            f"{max_megabytes} МБ."
        )

    try:
        message = (
            BytesParser(
                policy=policy.default
            )
            .parsebytes(
                raw_eml
            )
        )

    except Exception as error:
        raise EmlParsingError(
            "Не удалось разобрать "
            "структуру EML-файла."
        ) from error

    return extract_attachment_payloads(
        message
    )