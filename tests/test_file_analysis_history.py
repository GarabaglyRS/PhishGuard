from __future__ import annotations

import io

from pypdf import PdfWriter
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.db.models.analysis import (
    FileAnalysisRecord,
)
from app.services.file_analysis_service import (
    analyze_and_store_pdf,
)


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


def make_pdf_with_secret_url() -> bytes:
    writer = PdfWriter()

    writer.add_blank_page(
        width=595,
        height=842,
    )

    writer.add_uri(
        page_number=0,

        uri=(
            "https://example.com/private/"
            "document?token=VERY_SECRET_TOKEN"
        ),

        rect=[
            0,
            0,
            100,
            20,
        ],
    )

    buffer = io.BytesIO()

    writer.write(
        buffer
    )

    return buffer.getvalue()


def test_pdf_analysis_is_saved_with_uuid() -> None:
    engine = build_test_engine()

    with Session(
        bind=engine
    ) as database:

        result = analyze_and_store_pdf(
            raw_pdf=(
                make_pdf_with_secret_url()
            ),

            filename=(
                "very-secret-report.pdf"
            ),

            database=database,
        )

        assert result.analysis_id is not None

        record = database.get(
            FileAnalysisRecord,
            result.analysis_id,
        )

        assert record is not None

        assert len(
            record.file_sha256
        ) == 64


def test_pdf_history_does_not_store_secret_url() -> None:
    engine = build_test_engine()

    with Session(
        bind=engine
    ) as database:

        result = analyze_and_store_pdf(
            raw_pdf=(
                make_pdf_with_secret_url()
            ),

            filename=(
                "very-secret-report.pdf"
            ),

            database=database,
        )

        record = database.get(
            FileAnalysisRecord,
            result.analysis_id,
        )

        assert record is not None

        stored = str(
            {
                "urls": record.url_results,
                "evidence": (
                    record.structural_evidence
                ),
                "text_evidence": (
                    record.text_evidence
                ),
            }
        )

        assert (
            "VERY_SECRET_TOKEN"
            not in stored
        )

        assert (
            "/private/"
            not in stored
        )

        assert (
            "very-secret-report.pdf"
            not in stored
        )


def test_pdf_history_keeps_safe_origin() -> None:
    engine = build_test_engine()

    with Session(
        bind=engine
    ) as database:

        result = analyze_and_store_pdf(
            raw_pdf=(
                make_pdf_with_secret_url()
            ),

            filename="report.pdf",

            database=database,
        )

        record = database.get(
            FileAnalysisRecord,
            result.analysis_id,
        )

        assert record is not None

        assert record.url_results

        assert (
            record.url_results[0][
                "safe_url"
            ]
            == "https://example.com/"
        )