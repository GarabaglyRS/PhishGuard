from app.analyzers.email.attachment_rules import (
    evaluate_attachment,
)
from app.analyzers.email.schemas import (
    EmailAttachmentInfo,
)


def make_attachment(
    filename: str,
    extension: str,
) -> EmailAttachmentInfo:
    return EmailAttachmentInfo(
        filename=filename,
        safe_filename=filename,
        extension=extension,
        content_type=(
            "application/octet-stream"
        ),
        content_disposition=(
            "attachment"
        ),
        size_bytes=10,
        sha256="a" * 64,
    )


def get_codes(
    evidence,
) -> set[str]:
    return {
        item.code
        for item in evidence
    }


def test_executable_attachment_is_high_risk() -> None:
    attachment = make_attachment(
        "update.exe",
        "exe",
    )

    evidence = evaluate_attachment(
        attachment
    )

    assert (
        "EMAIL_ATTACHMENT_EXECUTABLE"
        in get_codes(
            evidence
        )
    )


def test_double_extension_is_detected() -> None:
    attachment = make_attachment(
        "invoice.pdf.exe",
        "exe",
    )

    evidence = evaluate_attachment(
        attachment
    )

    codes = get_codes(
        evidence
    )

    assert (
        "EMAIL_ATTACHMENT_EXECUTABLE"
        in codes
    )

    assert (
        "EMAIL_ATTACHMENT_DOUBLE_EXTENSION"
        in codes
    )


def test_macro_office_attachment_is_detected() -> None:
    attachment = make_attachment(
        "report.docm",
        "docm",
    )

    evidence = evaluate_attachment(
        attachment
    )

    assert (
        "EMAIL_ATTACHMENT_MACRO_OFFICE"
        in get_codes(
            evidence
        )
    )


def test_normal_pdf_is_not_dangerous_by_extension() -> None:
    attachment = make_attachment(
        "report.pdf",
        "pdf",
    )

    evidence = evaluate_attachment(
        attachment
    )

    assert evidence == []