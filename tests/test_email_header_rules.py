from email.message import EmailMessage

from app.analyzers.email.eml_parser import (
    parse_eml_bytes,
)
from app.analyzers.email.header_rules import (
    evaluate_email_headers,
)


def get_codes(
    evidence,
) -> set[str]:
    return {
        item.code
        for item in evidence
    }


def test_reply_to_domain_mismatch_is_detected() -> None:
    message = EmailMessage()

    message[
        "From"
    ] = (
        "Security "
        "<security@company.ru>"
    )

    message[
        "Reply-To"
    ] = (
        "attacker@example.net"
    )

    message[
        "To"
    ] = "user@company.ru"

    message.set_content(
        "Здравствуйте."
    )

    parsed = parse_eml_bytes(
        message.as_bytes()
    )

    evidence = (
        evaluate_email_headers(
            parsed
        )
    )

    assert (
        "EMAIL_FROM_REPLY_TO_MISMATCH"
        in get_codes(
            evidence
        )
    )


def test_same_reply_to_domain_is_not_flagged() -> None:
    message = EmailMessage()

    message[
        "From"
    ] = (
        "security@company.ru"
    )

    message[
        "Reply-To"
    ] = (
        "support@company.ru"
    )

    message[
        "To"
    ] = "user@company.ru"

    message.set_content(
        "Здравствуйте."
    )

    parsed = parse_eml_bytes(
        message.as_bytes()
    )

    evidence = (
        evaluate_email_headers(
            parsed
        )
    )

    assert (
        "EMAIL_FROM_REPLY_TO_MISMATCH"
        not in get_codes(
            evidence
        )
    )


def test_authentication_failures_are_detected() -> None:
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
        "dkim=fail header.d=example.com; "
        "dmarc=fail header.from=example.com"
    )

    message.set_content(
        "Здравствуйте."
    )

    parsed = parse_eml_bytes(
        message.as_bytes()
    )

    evidence = (
        evaluate_email_headers(
            parsed
        )
    )

    codes = get_codes(
        evidence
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


def test_missing_authentication_is_not_risk_by_itself() -> None:
    message = EmailMessage()

    message[
        "From"
    ] = "sender@example.com"

    message[
        "To"
    ] = "user@company.ru"

    message.set_content(
        "Здравствуйте."
    )

    parsed = parse_eml_bytes(
        message.as_bytes()
    )

    evidence = (
        evaluate_email_headers(
            parsed
        )
    )

    codes = get_codes(
        evidence
    )

    assert (
        "EMAIL_SPF_FAIL"
        not in codes
    )

    assert (
        "EMAIL_DKIM_FAIL"
        not in codes
    )

    assert (
        "EMAIL_DMARC_FAIL"
        not in codes
    )


def test_sender_subdomains_share_registered_domain() -> None:
    message = EmailMessage()

    message[
        "From"
    ] = (
        "Sender "
        "<sender@mail.example.com>"
    )

    message[
        "Reply-To"
    ] = (
        "contact@example.com"
    )

    message[
        "Return-Path"
    ] = (
        "bounce@bounce.example.com"
    )

    message[
        "To"
    ] = (
        "user@company.test"
    )

    message[
        "Authentication-Results"
    ] = (
        "mx.company.test; "
        "spf=pass; "
        "dkim=pass; "
        "dmarc=pass"
    )

    message.set_content(
        "Обычное информационное письмо."
    )

    parsed = parse_eml_bytes(
        message.as_bytes()
    )

    evidence = evaluate_email_headers(
        parsed
    )

    codes = get_codes(
        evidence
    )

    assert (
        "EMAIL_FROM_REPLY_TO_MISMATCH"
        not in codes
    )

    assert (
        "EMAIL_FROM_RETURN_PATH_MISMATCH"
        not in codes
    )