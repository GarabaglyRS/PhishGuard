from __future__ import annotations

import io
import zipfile

from datetime import (
    datetime,
    timezone,
)
from email.message import EmailMessage
from email.policy import SMTP
from pathlib import Path


PROJECT_ROOT = (
    Path(__file__)
    .resolve()
    .parents[1]
)


EMAIL_FIXTURE_DIR = (
    PROJECT_ROOT
    / "collector_stub"
    / "fixtures"
    / "email"
)


OUTPUT_PATH = (
    EMAIL_FIXTURE_DIR
    / "office_auto_deep.eml"
)


def build_docx() -> bytes:

    buffer = io.BytesIO()

    with zipfile.ZipFile(
        buffer,
        mode="w",
        compression=(
            zipfile.ZIP_DEFLATED
        ),
    ) as archive:

        archive.writestr(
            "[Content_Types].xml",
            "<Types/>",
        )

        archive.writestr(
            "word/document.xml",
            """
            <w:document
                xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
                <w:body>
                    <w:p>
                        <w:r>
                            <w:t>
                                Corporate access review.
                                Please verify the account
                                information in this document.
                            </w:t>
                        </w:r>
                    </w:p>
                </w:body>
            </w:document>
            """,
        )

        # Детерминированный structural MEDIUM:
        # embedded/OLE object.
        archive.writestr(
            "word/embeddings/"
            "oleObject1.bin",
            b"synthetic embedded object",
        )

    return (
        buffer.getvalue()
    )


def build_xlsx() -> bytes:

    buffer = io.BytesIO()

    with zipfile.ZipFile(
        buffer,
        mode="w",
        compression=(
            zipfile.ZIP_DEFLATED
        ),
    ) as archive:

        archive.writestr(
            "[Content_Types].xml",
            "<Types/>",
        )

        archive.writestr(
            "xl/workbook.xml",
            """
            <workbook
                xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
                <sheets>
                    <sheet
                        name="Finance"
                        sheetId="1"
                        state="hidden"/>
                </sheets>
            </workbook>
            """,
        )

        archive.writestr(
            "xl/sharedStrings.xml",
            """
            <sst
                xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
                <si>
                    <t>
                        Quarterly corporate finance report.
                    </t>
                </si>
            </sst>
            """,
        )

        archive.writestr(
            "xl/worksheets/sheet1.xml",
            """
            <worksheet
                xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
                <sheetData>
                    <row r="1">
                        <c r="A1" t="s">
                            <v>0</v>
                        </c>
                    </row>
                </sheetData>
            </worksheet>
            """,
        )

        # External link + hidden sheet
        # создают объяснимый structural signal.
        archive.writestr(
            "xl/externalLinks/"
            "externalLink1.xml",
            "<externalLink/>",
        )

    return (
        buffer.getvalue()
    )


def main() -> None:

    EMAIL_FIXTURE_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    now = datetime.now(
        timezone.utc
    )

    message = EmailMessage()

    message["From"] = (
        "reports@company.test"
    )

    message["To"] = (
        "employee@company.test"
    )

    message["Subject"] = (
        "Office document validation"
    )

    message["Date"] = (
        now.strftime(
            "%a, %d %b %Y %H:%M:%S +0000"
        )
    )

    # Каждый запуск создаёт новый event_id
    # в Collector Stub.
    message["Message-ID"] = (
        "<office-auto-deep-"
        + now.strftime(
            "%Y%m%d%H%M%S%f"
        )
        + "@company.test>"
    )

    message.set_content(
        (
            "Synthetic corporate message "
            "for DOCX/XLSX attachment testing."
        )
    )

    docx = build_docx()

    message.add_attachment(
        docx,

        maintype="application",

        subtype=(
            "vnd.openxmlformats-officedocument."
            "wordprocessingml.document"
        ),

        filename="access_review.docx",
    )

    xlsx = build_xlsx()

    message.add_attachment(
        xlsx,

        maintype="application",

        subtype=(
            "vnd.openxmlformats-officedocument."
            "spreadsheetml.sheet"
        ),

        filename="finance_report.xlsx",
    )

    OUTPUT_PATH.write_bytes(
        message.as_bytes(
            policy=SMTP
        )
    )

    print(
        "Created:",
        OUTPUT_PATH,
    )


if __name__ == "__main__":
    main()