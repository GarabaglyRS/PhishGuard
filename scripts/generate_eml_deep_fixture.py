from __future__ import annotations

from email.message import EmailMessage
from email import policy
from pathlib import Path


PROJECT_ROOT = (
    Path(__file__)
    .resolve()
    .parents[1]
)


PDF_PATH = (
    PROJECT_ROOT
    / "collector_stub"
    / "fixtures"
    / "messenger"
    / "auto_deep_medium.pdf"
)


EMAIL_PATH = (
    PROJECT_ROOT
    / "collector_stub"
    / "fixtures"
    / "email"
    / "eml_deep_pdf_001.eml"
)


def main() -> None:

    if not PDF_PATH.is_file():
        raise FileNotFoundError(
            f"PDF fixture не найден: "
            f"{PDF_PATH}"
        )

    message = EmailMessage(
        policy=policy.default
    )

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
        "Subject"
    ] = (
        "Внутренний отчёт"
    )

    message[
        "Date"
    ] = (
        "Tue, 29 Sep 2026 "
        "21:30:00 +0300"
    )

    message[
        "Message-ID"
    ] = (
        "<eml-deep-pdf-001"
        "@company.test>"
    )

    message.set_content(
        (
            "Здравствуйте.\n\n"
            "Направляю внутренний отчёт "
            "во вложении.\n"
        )
    )

    raw_pdf = (
        PDF_PATH.read_bytes()
    )

    message.add_attachment(
        raw_pdf,

        maintype="application",

        subtype="pdf",

        filename=(
            "internal_report.pdf"
        ),
    )

    EMAIL_PATH.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    EMAIL_PATH.write_bytes(
        message.as_bytes(
            policy=policy.default
        )
    )

    print(
        "EML-DEEP fixture created:"
    )

    print(
        EMAIL_PATH
    )

    print()

    print(
        "Contains PDF:"
    )

    print(
        PDF_PATH
    )


if __name__ == "__main__":
    main()