from email.message import (
    EmailMessage,
)

from sqlalchemy import (
    create_engine,
)
from sqlalchemy.orm import (
    Session,
)
from sqlalchemy.pool import (
    StaticPool,
)

from app.db.base import Base
from app.services.email_analysis_service import (
    analyze_and_store_email,
)
from app.db.models.analysis import (
    EmailAnalysisRecord,
)

import io

from pypdf import PdfWriter

def build_test_engine():
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",

        connect_args={
            "check_same_thread": False,
        },

        poolclass=StaticPool,
    )

    Base.metadata.create_all(
        bind=engine
    )

    return engine


def make_email() -> bytes:
    message = EmailMessage()

    message[
        "Subject"
    ] = (
        "Внутренний секретный проект"
    )

    message[
        "From"
    ] = (
        "Sarah "
        "<sarah@mail.example.com>"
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
        "employee@company.test"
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
        (
            "Конфиденциальное содержание. "
            "https://example.com/private?"
            "token=VERY_SECRET_TOKEN"
        )
    )

    message.add_attachment(
        b"secret attachment content",
        maintype="application",
        subtype="pdf",
        filename=(
            "confidential-contract.pdf"
        ),
    )

    return message.as_bytes()


def test_email_analysis_is_saved() -> None:
    engine = build_test_engine()

    database = Session(
        bind=engine
    )

    try:
        result = (
            analyze_and_store_email(
                raw_eml=make_email(),
                database=database,
            )
        )

        assert (
            result.analysis_id
            is not None
        )

        record = database.get(
            EmailAnalysisRecord,
            result.analysis_id,
        )

        assert record is not None

        assert len(
            record.eml_sha256
        ) == 64

        assert (
            record.subject_length
            > 0
        )

        assert (
            record.sender_domains
            == ["example.com"]
        )

        assert (
            record.spf_results
            == ["pass"]
        )

        assert (
            record.dkim_results
            == ["pass"]
        )

        assert (
            record.dmarc_results
            == ["pass"]
        )

    finally:
        database.close()


def test_email_history_does_not_store_raw_content() -> None:
    engine = build_test_engine()

    database = Session(
        bind=engine
    )

    try:
        result = (
            analyze_and_store_email(
                raw_eml=make_email(),
                database=database,
            )
        )

        record = database.get(
            EmailAnalysisRecord,
            result.analysis_id,
        )

        assert record is not None

        combined_storage = str(
            {
                "sender_domains": (
                    record.sender_domains
                ),

                "reply_to_domains": (
                    record.reply_to_domains
                ),

                "return_path_domains": (
                    record.return_path_domains
                ),

                "header_evidence": (
                    record.header_evidence
                ),

                "text_evidence": (
                    record.text_evidence
                ),

                "nlp_categories": (
                    record.nlp_categories
                ),

                "url_results": (
                    record.url_results
                ),

                "attachment_results": (
                    record.attachment_results
                ),

                "attachment_evidence": (
                    record.attachment_evidence
                ),
            }
        )

        assert (
            "Внутренний секретный проект"
            not in combined_storage
        )

        assert (
            "Конфиденциальное содержание"
            not in combined_storage
        )

        assert (
            "VERY_SECRET_TOKEN"
            not in combined_storage
        )

        assert (
            "/private"
            not in combined_storage
        )

        assert (
            "confidential-contract.pdf"
            not in combined_storage
        )

        assert (
            "employee@company.test"
            not in combined_storage
        )

    finally:
        database.close()


def test_email_history_stores_safe_url_only() -> None:
    engine = build_test_engine()

    database = Session(
        bind=engine
    )

    try:
        result = (
            analyze_and_store_email(
                raw_eml=make_email(),
                database=database,
            )
        )

        record = database.get(
            EmailAnalysisRecord,
            result.analysis_id,
        )

        assert record is not None

        for url_result in (
            record.url_results
        ):
            safe_url = (
                url_result[
                    "safe_url"
                ]
            )

            assert (
                "VERY_SECRET_TOKEN"
                not in safe_url
            )

            assert (
                "/private"
                not in safe_url
            )

            assert (
                "?"
                not in safe_url
            )

    finally:
        database.close()

def make_email_with_pdf_attachment() -> bytes:
    writer = PdfWriter()

    writer.add_blank_page(
        width=595,
        height=842,
    )

    writer.add_uri(
        page_number=0,

        uri=(
            "https://example.com/"
            "secret/document?"
            "token=PDF_SECRET_TOKEN"
        ),

        rect=[
            0,
            0,
            100,
            20,
        ],
    )

    pdf_buffer = io.BytesIO()

    writer.write(
        pdf_buffer
    )

    message = EmailMessage()

    message[
        "From"
    ] = "sender@example.com"

    message[
        "To"
    ] = "user@example.com"

    message.set_content(
        "Документ во вложении."
    )

    message.add_attachment(
        pdf_buffer.getvalue(),

        maintype="application",

        subtype="pdf",

        filename=(
            "secret-document.pdf"
        ),
    )

    return message.as_bytes()


def test_pdf_attachment_history_is_privacy_safe() -> None:
    engine = build_test_engine()

    database = Session(
        bind=engine
    )

    try:
        result = (
            analyze_and_store_email(
                raw_eml=(
                    make_email_with_pdf_attachment()
                ),

                database=database,
            )
        )

        record = database.get(
            EmailAnalysisRecord,
            result.analysis_id,
        )

        assert record is not None

        stored = str(
            record.attachment_results
        )

        assert (
            "PDF_SECRET_TOKEN"
            not in stored
        )

        assert (
            "/secret/document"
            not in stored
        )

        assert (
            "secret-document.pdf"
            not in stored
        )

        assert (
            "pdf_analysis"
            in stored
        )

    finally:
        database.close()