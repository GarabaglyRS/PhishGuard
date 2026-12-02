from email.message import EmailMessage

from app.analyzers.email.analyzer import (
    analyze_email,
)


def get_header_codes(
    result,
) -> set[str]:
    return {
        item.code
        for item
        in result.header_evidence
    }


def get_attachment_codes(
    result,
) -> set[str]:
    return {
        item.code
        for item
        in result.attachment_evidence
    }


def test_benign_email_has_low_risk() -> None:
    message = EmailMessage()

    message[
        "Subject"
    ] = "Плановая встреча"

    message[
        "From"
    ] = "ivan@company.ru"

    message[
        "To"
    ] = "user@company.ru"

    message[
        "Reply-To"
    ] = "ivan@company.ru"

    message.set_content(
        (
            "Здравствуйте. "
            "Встреча состоится завтра "
            "в 11:00."
        )
    )

    result = analyze_email(
        message.as_bytes()
    )

    assert result.risk_level == "low"

    assert result.score < 25


def test_phishing_text_is_analyzed() -> None:
    message = EmailMessage()

    message[
        "Subject"
    ] = (
        "Срочно подтвердите аккаунт"
    )

    message[
        "From"
    ] = (
        "security@company.ru"
    )

    message[
        "To"
    ] = "user@company.ru"

    message.set_content(
        (
            "Немедленно сообщите код "
            "из СМС службе безопасности. "
            "Иначе аккаунт будет заблокирован."
        )
    )

    result = analyze_email(
        message.as_bytes()
    )

    assert result.text_analysis is not None

    assert result.text_score >= 25

    assert result.score >= 25


def test_hidden_html_url_is_analyzed() -> None:
    message = EmailMessage()

    message[
        "Subject"
    ] = "Корпоративный портал"

    message[
        "From"
    ] = (
        "security@company.ru"
    )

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
                <a href="https://g00gle.com/login">
                    Корпоративный портал
                </a>
            </body>
        </html>
        """,
        subtype="html",
    )

    result = analyze_email(
        message.as_bytes()
    )

    assert result.has_urls is True

    assert result.url_count == 1

    assert (
        result.urls[0].hostname
        == "g00gle.com"
    )

    assert result.url_score >= 45


def test_duplicate_url_is_analyzed_once() -> None:
    message = EmailMessage()

    message[
        "From"
    ] = "sender@example.com"

    message[
        "To"
    ] = "user@example.com"

    message.set_content(
        (
            "Откройте "
            "https://g00gle.com/login"
        )
    )

    message.add_alternative(
        """
        <html>
            <body>
                <a href="https://g00gle.com/login">
                    Открыть
                </a>
            </body>
        </html>
        """,
        subtype="html",
    )

    result = analyze_email(
        message.as_bytes()
    )

    assert result.url_count == 1


def test_authentication_failures_raise_risk() -> None:
    message = EmailMessage()

    message[
        "From"
    ] = (
        "sender@example.com"
    )

    message[
        "To"
    ] = (
        "user@company.ru"
    )

    message[
        "Authentication-Results"
    ] = (
        "mx.company.ru; "
        "spf=fail smtp.mailfrom=example.com; "
        "dkim=fail header.d=example.com; "
        "dmarc=fail header.from=example.com"
    )

    message.set_content(
        "Здравствуйте."
    )

    result = analyze_email(
        message.as_bytes()
    )

    codes = get_header_codes(
        result
    )

    assert (
        "EMAIL_SPF_FAIL"
        in codes
    )

    assert (
        "EMAIL_DKIM_FAIL"
        in codes
    )

    assert (
        "EMAIL_DMARC_FAIL"
        in codes
    )

    assert result.header_score >= 60

    assert result.risk_level == "high"


def test_dangerous_attachment_raises_risk() -> None:
    message = EmailMessage()

    message[
        "From"
    ] = "sender@example.com"

    message[
        "To"
    ] = "user@company.ru"

    message.set_content(
        "Файл во вложении."
    )

    message.add_attachment(
        b"fake executable",
        maintype="application",
        subtype="octet-stream",
        filename="invoice.pdf.exe",
    )

    result = analyze_email(
        message.as_bytes()
    )

    codes = get_attachment_codes(
        result
    )

    assert (
        "EMAIL_ATTACHMENT_EXECUTABLE"
        in codes
    )

    assert (
        "EMAIL_ATTACHMENT_DOUBLE_EXTENSION"
        in codes
    )

    assert (
        result.attachment_score
        >= 60
    )

    assert result.risk_level == "high"


def test_empty_body_does_not_crash() -> None:
    message = EmailMessage()

    message[
        "From"
    ] = "sender@example.com"

    message[
        "To"
    ] = "user@example.com"

    result = analyze_email(
        message.as_bytes()
    )

    assert result.text_analysis is None

    assert result.text_score == 0