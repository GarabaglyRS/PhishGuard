from __future__ import annotations

from datetime import (
    datetime,
    timedelta,
    timezone,
)
from email.message import EmailMessage
from email.utils import format_datetime
from io import BytesIO
from pathlib import Path

from pypdf import PdfWriter
from pypdf.generic import (
    DecodedStreamObject,
    DictionaryObject,
    NameObject,
)


PROJECT_DIR = (
    Path(__file__)
    .resolve()
    .parents[1]
)


EMAIL_FIXTURE_DIR = (
    PROJECT_DIR
    / "collector_stub"
    / "fixtures"
    / "email"
)


MEETING_PDF_PATH = (
    EMAIL_FIXTURE_DIR
    / "meeting_agenda.pdf"
)


SECURITY_PDF_PATH = (
    EMAIL_FIXTURE_DIR
    / "security_notice.pdf"
)


NOTES_PATH = (
    EMAIL_FIXTURE_DIR
    / "notes.txt"
)


EML_PATH = (
    EMAIL_FIXTURE_DIR
    / "legitimate_with_multiple_attachments.eml"
)


def _escape_pdf_text(
    value: str,
) -> str:
    """
    Экранирует строку для простого
    PDF content stream.
    """

    return (
        value
        .replace(
            "\\",
            "\\\\",
        )
        .replace(
            "(",
            "\\(",
        )
        .replace(
            ")",
            "\\)",
        )
    )


def build_text_pdf(
    *,
    text: str,
    title: str,
    add_javascript: bool = False,
) -> bytes:
    """
    Создаёт небольшой synthetic PDF.

    Используется стандартный Helvetica,
    поэтому тестовый текст здесь ASCII.

    add_javascript=True добавляет
    структурный признак JavaScript,
    который должен быть замечен
    существующим PDF Analyzer.
    """

    writer = PdfWriter()

    page = writer.add_blank_page(
        width=612,
        height=792,
    )

    font = DictionaryObject(
        {
            NameObject(
                "/Type"
            ): NameObject(
                "/Font"
            ),

            NameObject(
                "/Subtype"
            ): NameObject(
                "/Type1"
            ),

            NameObject(
                "/BaseFont"
            ): NameObject(
                "/Helvetica"
            ),
        }
    )

    font_reference = (
        writer._add_object(
            font
        )
    )

    resources = DictionaryObject(
        {
            NameObject(
                "/Font"
            ): DictionaryObject(
                {
                    NameObject(
                        "/F1"
                    ): font_reference,
                }
            ),
        }
    )

    page[
        NameObject(
            "/Resources"
        )
    ] = resources

    escaped_text = (
        _escape_pdf_text(
            text
        )
    )

    stream = DecodedStreamObject()

    stream.set_data(
        (
            "BT "
            "/F1 12 Tf "
            "72 720 Td "
            f"({escaped_text}) Tj "
            "ET"
        ).encode(
            "latin-1"
        )
    )

    stream_reference = (
        writer._add_object(
            stream
        )
    )

    page[
        NameObject(
            "/Contents"
        )
    ] = stream_reference

    writer.add_metadata(
        {
            "/Title": title,
            "/Author": (
                "Synthetic diploma fixture"
            ),
        }
    )

    if add_javascript:

        writer.add_js(
            (
                "app.alert("
                "'Synthetic security test'"
                ");"
            )
        )

    buffer = BytesIO()

    writer.write(
        buffer
    )

    return buffer.getvalue()


def create_meeting_agenda_pdf() -> bytes:
    """
    Нейтральный безопасный PDF.
    """

    return build_text_pdf(
        text=(
            "Meeting agenda: "
            "project status, milestones, "
            "budget review and next steps."
        ),

        title=(
            "Meeting agenda"
        ),

        add_javascript=False,
    )


def create_security_notice_pdf() -> bytes:
    """
    Synthetic PDF с подозрительными
    признаками для тестирования.

    Он не является настоящим вредоносным
    документом и ничего опасного
    не выполняет.

    В нём есть:

    - social-engineering текст;
    - JavaScript-признак структуры PDF.

    Реальный risk score заранее
    не задаётся.
    """

    return build_text_pdf(
        text=(
            "URGENT SECURITY VERIFICATION. "
            "Enter your account password "
            "immediately or access will "
            "be disabled."
        ),

        title=(
            "Synthetic security notice"
        ),

        add_javascript=True,
    )


def create_notes() -> str:
    """
    Обычное не-PDF вложение.
    """

    return (
        "Meeting notes.\n"
        "Discuss project milestones "
        "and prepare the next report.\n"
    )


def build_email(
    *,
    meeting_pdf: bytes,
    security_pdf: bytes,
    notes: str,
) -> bytes:
    """
    Создаёт multipart EML
    с тремя вложениями.
    """

    message = EmailMessage()

    message[
        "From"
    ] = (
        "colleague@company.test"
    )

    message[
        "To"
    ] = (
        "employee@company.test"
    )

    message[
        "Reply-To"
    ] = (
        "colleague@company.test"
    )

    message[
        "Return-Path"
    ] = (
        "<colleague@company.test>"
    )

    message[
        "Subject"
    ] = (
        "Документы к завтрашнему совещанию"
    )

    event_time = datetime(
        2026,
        9,
        12,
        11,
        0,
        0,
        tzinfo=timezone(
            timedelta(
                hours=3
            )
        ),
    )

    message[
        "Date"
    ] = format_datetime(
        event_time
    )

    message[
        "Message-ID"
    ] = (
        "<multi-attachments-001"
        "@company.test>"
    )

    message[
        "Authentication-Results"
    ] = (
        "mail.company.test; "
        "spf=pass "
        "smtp.mailfrom=company.test; "
        "dkim=pass "
        "header.d=company.test; "
        "dmarc=pass "
        "header.from=company.test"
    )

    message[
        "Received-SPF"
    ] = (
        "pass "
        "(mail.company.test: "
        "domain of company.test "
        "designates internal sender)"
    )

    message.set_content(
        (
            "Здравствуйте.\n\n"
            "Направляю материалы "
            "к завтрашнему совещанию.\n"
            "Пожалуйста, ознакомьтесь "
            "с документами.\n\n"
            "С уважением."
        )
    )

    message.add_attachment(
        meeting_pdf,
        maintype="application",
        subtype="pdf",
        filename=(
            "meeting_agenda.pdf"
        ),
    )

    message.add_attachment(
        security_pdf,
        maintype="application",
        subtype="pdf",
        filename=(
            "security_notice.pdf"
        ),
    )

    message.add_attachment(
        notes,
        subtype="plain",
        filename="notes.txt",
    )

    return message.as_bytes()


def main() -> None:

    EMAIL_FIXTURE_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    meeting_pdf = (
        create_meeting_agenda_pdf()
    )

    security_pdf = (
        create_security_notice_pdf()
    )

    notes = create_notes()

    MEETING_PDF_PATH.write_bytes(
        meeting_pdf
    )

    SECURITY_PDF_PATH.write_bytes(
        security_pdf
    )

    NOTES_PATH.write_text(
        notes,
        encoding="utf-8",
    )

    raw_eml = build_email(
        meeting_pdf=meeting_pdf,
        security_pdf=security_pdf,
        notes=notes,
    )

    EML_PATH.write_bytes(
        raw_eml
    )

    print(
        "Synthetic Email fixture created:"
    )

    print(
        f"  {MEETING_PDF_PATH.name}: "
        f"{MEETING_PDF_PATH.stat().st_size} bytes"
    )

    print(
        f"  {SECURITY_PDF_PATH.name}: "
        f"{SECURITY_PDF_PATH.stat().st_size} bytes"
    )

    print(
        f"  {NOTES_PATH.name}: "
        f"{NOTES_PATH.stat().st_size} bytes"
    )

    print(
        f"  {EML_PATH.name}: "
        f"{EML_PATH.stat().st_size} bytes"
    )


if __name__ == "__main__":
    main()