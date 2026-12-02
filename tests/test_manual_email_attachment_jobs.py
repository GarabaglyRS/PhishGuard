from __future__ import annotations

import io
import zipfile

from email.message import (
    EmailMessage,
)

from sqlalchemy import (
    create_engine,
    select,
)
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.db.models.analysis import (
    AnalysisJobRecord,
)
from app.services.analysis_job_service import (
    create_analysis_job,
)
from app.services import (
    manual_email_attachment_job_service
    as service,
)


OWNER = (
    "33333333-3333-4333-"
    "8333-333333333333"
)


test_engine = create_engine(
    "sqlite+pysqlite:///:memory:",

    connect_args={
        "check_same_thread": False,
    },

    poolclass=StaticPool,
)


Base.metadata.create_all(
    bind=test_engine
)


def clear_database() -> None:

    with Session(
        bind=test_engine
    ) as database:

        database.query(
            AnalysisJobRecord
        ).delete()

        database.commit()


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
                                Corporate document.
                            </w:t>
                        </w:r>
                    </w:p>
                </w:body>
            </w:document>
            """,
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
                        name="Sheet1"
                        sheetId="1"
                        state="visible"/>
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
                        Spreadsheet text.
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
                        <c
                            r="A1"
                            t="s"
                        >
                            <v>0</v>
                        </c>
                    </row>
                </sheetData>
            </worksheet>
            """,
        )

    return (
        buffer.getvalue()
    )


def build_pdf() -> bytes:

    return (
        b"%PDF-1.4\n"
        b"1 0 obj\n"
        b"<< /Type /Catalog >>\n"
        b"endobj\n"
        b"%%EOF"
    )


def build_eml() -> tuple[
    bytes,
    bytes,
    bytes,
    bytes,
]:

    docx = build_docx()

    xlsx = build_xlsx()

    pdf = build_pdf()

    message = EmailMessage()

    message[
        "Subject"
    ] = (
        "Manual attachment test"
    )

    message[
        "From"
    ] = (
        "sender@example.com"
    )

    message[
        "To"
    ] = (
        "employee@example.com"
    )

    message.set_content(
        "Test message."
    )

    message.add_attachment(
        docx,

        maintype="application",

        subtype=(
            "vnd.openxmlformats-officedocument."
            "wordprocessingml.document"
        ),

        filename="report.docx",
    )

    message.add_attachment(
        xlsx,

        maintype="application",

        subtype=(
            "vnd.openxmlformats-officedocument."
            "spreadsheetml.sheet"
        ),

        filename="table.xlsx",
    )

    message.add_attachment(
        pdf,

        maintype="application",

        subtype="pdf",

        filename="document.pdf",
    )

    message.add_attachment(
        b"ordinary text",

        maintype="text",

        subtype="plain",

        filename="notes.txt",
    )

    return (
        message.as_bytes(),
        pdf,
        docx,
        xlsx,
    )


def test_manual_email_creates_file_child_jobs(
    monkeypatch,
) -> None:

    clear_database()

    (
        raw_eml,
        pdf,
        docx,
        xlsx,
    ) = build_eml()

    calls: list[
        dict
    ] = []

    def fake_file_fast_with_handoff(
        **kwargs,
    ) -> None:

        calls.append(
            kwargs
        )

    monkeypatch.setattr(
        service,

        "run_file_fast_job_with_handoff",

        fake_file_fast_with_handoff,
    )

    with Session(
        bind=test_engine
    ) as database:

        parent = create_analysis_job(
            database=database,

            owner_session_id=(
                OWNER
            ),

            analysis_type="email",

            mode="standard",
        )

        parent_job_id = (
            parent.id
        )

    results = (
        service.run_manual_email_document_jobs(
            bind=test_engine,

            email_job_id=(
                parent_job_id
            ),

            raw_eml=(
                raw_eml
            ),
        )
    )

    assert len(
        results
    ) == 3

    assert {
        item.detected_type
        for item in results
    } == {
        "pdf",
        "docx",
        "xlsx",
    }

    assert len(
        calls
    ) == 3

    filenames = {
        call[
            "filename"
        ]
        for call in calls
    }

    assert filenames == {
        "document.pdf",
        "report.docx",
        "table.xlsx",
    }

    payloads = {
        call[
            "filename"
        ]: call[
            "raw_file"
        ]
        for call in calls
    }

    assert (
        payloads[
            "document.pdf"
        ]
        == pdf
    )

    assert (
        payloads[
            "report.docx"
        ]
        == docx
    )

    assert (
        payloads[
            "table.xlsx"
        ]
        == xlsx
    )

    with Session(
        bind=test_engine
    ) as database:

        children = list(
            database.execute(
                select(
                    AnalysisJobRecord
                )
                .where(
                    AnalysisJobRecord
                    .parent_job_id
                    == parent_job_id
                )
                .where(
                    AnalysisJobRecord
                    .analysis_type
                    == "file"
                )
                .where(
                    AnalysisJobRecord
                    .mode
                    == "fast"
                )
            )
            .scalars()
            .all()
        )

    assert len(
        children
    ) == 3

    assert all(
        child.owner_session_id
        == OWNER

        for child in children
    )


def test_plain_attachment_does_not_create_file_job(
    monkeypatch,
) -> None:

    clear_database()

    message = EmailMessage()

    message[
        "Subject"
    ] = "TXT only"

    message[
        "From"
    ] = "sender@example.com"

    message[
        "To"
    ] = "employee@example.com"

    message.set_content(
        "Test."
    )

    message.add_attachment(
        b"ordinary text",

        maintype="text",

        subtype="plain",

        filename="notes.txt",
    )

    raw_eml = (
        message.as_bytes()
    )

    calls: list[
        dict
    ] = []

    monkeypatch.setattr(
        service,

        "run_file_fast_job_with_handoff",

        lambda **kwargs: (
            calls.append(
                kwargs
            )
        ),
    )

    with Session(
        bind=test_engine
    ) as database:

        parent = create_analysis_job(
            database=database,

            owner_session_id=(
                OWNER
            ),

            analysis_type="email",

            mode="standard",
        )

        parent_job_id = (
            parent.id
        )

    results = (
        service.run_manual_email_document_jobs(
            bind=test_engine,

            email_job_id=(
                parent_job_id
            ),

            raw_eml=(
                raw_eml
            ),
        )
    )

    assert results == []

    assert calls == []

    with Session(
        bind=test_engine
    ) as database:

        children = list(
            database.execute(
                select(
                    AnalysisJobRecord
                )
                .where(
                    AnalysisJobRecord
                    .parent_job_id
                    == parent_job_id
                )
            )
            .scalars()
            .all()
        )

    assert children == []