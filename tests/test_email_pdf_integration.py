from __future__ import annotations

import io

from email.message import EmailMessage

from pypdf import PdfWriter

from app.analyzers.email.analyzer import (
    analyze_email,
)


def build_pdf(
    *,
    javascript: bool = False,
) -> bytes:
    writer = PdfWriter()

    writer.add_blank_page(
        width=595,
        height=842,
    )

    if javascript:
        writer.add_js(
            "app.alert('test');"
        )

    buffer = io.BytesIO()

    writer.write(
        buffer
    )

    return buffer.getvalue()


def build_email_with_pdf(
    pdf_bytes: bytes,
) -> bytes:
    message = EmailMessage()

    message[
        "From"
    ] = "sender@example.com"

    message[
        "To"
    ] = "user@example.com"

    message[
        "Subject"
    ] = ""

    message.set_content(
        ""
    )

    message.add_attachment(
        pdf_bytes,

        maintype="application",

        subtype="pdf",

        filename="document.pdf",
    )

    return message.as_bytes()


def test_pdf_attachment_is_analyzed() -> None:
    raw_email = build_email_with_pdf(
        build_pdf()
    )

    result = analyze_email(
        raw_email
    )

    assert (
        result.pdf_attachment_count
        == 1
    )

    assert len(
        result.pdf_attachment_analyses
    ) == 1

    pdf_result = (
        result
        .pdf_attachment_analyses[0]
    )

    assert (
        pdf_result
        .inspection
        .detected_type
        == "pdf"
    )


def test_javascript_pdf_raises_email_attachment_risk() -> None:
    raw_email = build_email_with_pdf(
        build_pdf(
            javascript=True
        )
    )

    result = analyze_email(
        raw_email
    )

    assert (
        result.pdf_attachment_count
        == 1
    )

    pdf_result = (
        result
        .pdf_attachment_analyses[0]
    )

    assert (
        pdf_result.has_javascript
        is True
    )

    assert (
        pdf_result.score
        >= 60
    )

    assert (
        result.attachment_score
        >= 60
    )

    assert (
        result.risk_level
        == "high"
    )


def test_normal_pdf_does_not_become_dangerous_by_itself() -> None:
    raw_email = build_email_with_pdf(
        build_pdf()
    )

    result = analyze_email(
        raw_email
    )

    assert (
        result.pdf_attachment_count
        == 1
    )

    assert (
        result
        .pdf_attachment_analyses[0]
        .score
        < 25
    )