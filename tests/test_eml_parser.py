from email.message import EmailMessage

import pytest

from app.analyzers.email.eml_parser import (
    EmlParsingError,
    parse_eml_bytes,
)


def test_basic_email_is_parsed() -> None:
    message = EmailMessage()

    message[
        "Subject"
    ] = "Плановая встреча"

    message[
        "From"
    ] = (
        "Иван Иванов "
        "<ivan@example.com>"
    )

    message[
        "To"
    ] = "user@company.ru"

    message[
        "Reply-To"
    ] = "support@example.com"

    message[
        "Message-ID"
    ] = "<test-123@example.com>"

    message.set_content(
        (
            "Здравствуйте. "
            "Встреча состоится завтра."
        )
    )

    result = parse_eml_bytes(
        message.as_bytes()
    )

    assert (
        result.subject
        == "Плановая встреча"
    )

    assert (
        result.from_addresses[0].address
        == "ivan@example.com"
    )

    assert (
        result.from_addresses[0].domain
        == "example.com"
    )

    assert (
        result.to_addresses[0].address
        == "user@company.ru"
    )

    assert (
        result.reply_to_addresses[0].address
        == "support@example.com"
    )

    assert (
        "Встреча состоится завтра"
        in result.body_text
    )

    assert result.has_plain_text is True

    assert result.attachment_count == 0


def test_authentication_results_are_parsed() -> None:
    message = EmailMessage()

    message[
        "From"
    ] = "sender@example.com"

    message[
        "To"
    ] = "user@company.ru"

    message[
        "Authentication-Results"
    ] = (
        "mx.company.ru; "
        "spf=fail smtp.mailfrom=example.com; "
        "dkim=pass header.d=example.com; "
        "dmarc=fail header.from=example.com"
    )

    message.set_content(
        "Тестовое письмо."
    )

    result = parse_eml_bytes(
        message.as_bytes()
    )

    assert (
        result
        .authentication
        .spf_results
        == ["fail"]
    )

    assert (
        result
        .authentication
        .dkim_results
        == ["pass"]
    )

    assert (
        result
        .authentication
        .dmarc_results
        == ["fail"]
    )


def test_html_link_is_extracted() -> None:
    message = EmailMessage()

    message[
        "From"
    ] = "security@example.com"

    message[
        "To"
    ] = "user@company.ru"

    message.set_content(
        "Откройте корпоративный портал."
    )

    message.add_alternative(
        """
        <html>
            <body>
                <p>
                    Откройте корпоративный портал.
                </p>

                <a href="https://g00gle.com/login">
                    Корпоративный портал
                </a>
            </body>
        </html>
        """,
        subtype="html",
    )

    result = parse_eml_bytes(
        message.as_bytes()
    )

    assert result.has_html is True

    assert (
        "https://g00gle.com/login"
        in result.html_links
    )


def test_attachment_metadata_is_extracted() -> None:
    message = EmailMessage()

    message[
        "From"
    ] = "sender@example.com"

    message[
        "To"
    ] = "user@company.ru"

    message.set_content(
        "Документ во вложении."
    )

    attachment_payload = (
        b"fake pdf content"
    )

    message.add_attachment(
        attachment_payload,
        maintype="application",
        subtype="pdf",
        filename="invoice.pdf",
    )

    result = parse_eml_bytes(
        message.as_bytes()
    )

    assert result.attachment_count == 1

    attachment = (
        result.attachments[0]
    )

    assert (
        attachment.safe_filename
        == "invoice.pdf"
    )

    assert (
        attachment.extension
        == "pdf"
    )

    assert (
        attachment.content_type
        == "application/pdf"
    )

    assert (
        attachment.size_bytes
        == len(
            attachment_payload
        )
    )

    assert len(
        attachment.sha256
    ) == 64


def test_dangerous_attachment_filename_is_sanitized() -> None:
    message = EmailMessage()

    message[
        "From"
    ] = "sender@example.com"

    message[
        "To"
    ] = "user@company.ru"

    message.set_content(
        "Вложение."
    )

    message.add_attachment(
        b"payload",
        maintype="application",
        subtype="octet-stream",
        filename=(
            "../../dangerous.exe"
        ),
    )

    result = parse_eml_bytes(
        message.as_bytes()
    )

    assert (
        result
        .attachments[0]
        .safe_filename
        == "dangerous.exe"
    )


def test_empty_eml_is_rejected() -> None:
    with pytest.raises(
        EmlParsingError
    ):
        parse_eml_bytes(
            b""
        )