from __future__ import annotations

from pathlib import Path

import pytest

from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.analyzers.email.analyzer import (
    analyze_email,
)
from app.analyzers.email.attachment_content_analyzer import (
    analyze_pdf_email_attachments,
)
from app.analyzers.email.eml_parser import (
    parse_eml_attachment_payloads,
    parse_eml_bytes,
)
from app.db.base import Base
from app.db.models.analysis import (
    EmailAnalysisRecord,
)
from app.services.email_analysis_history_service import (
    save_email_analysis,
)
from collector_stub.events import (
    build_email_event,
)


PROJECT_DIR = (
    Path(__file__)
    .resolve()
    .parents[1]
)


FIXTURE_PATH = (
    PROJECT_DIR
    / "collector_stub"
    / "fixtures"
    / "email"
    / "legitimate_with_multiple_attachments.eml"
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


@pytest.fixture(
    scope="module"
)
def raw_eml() -> bytes:

    assert (
        FIXTURE_PATH.is_file()
    ), (
        "Сначала запустите "
        "scripts/"
        "create_email_multiple_attachments_fixture.py"
    )

    return (
        FIXTURE_PATH.read_bytes()
    )


@pytest.fixture(
    scope="module"
)
def analysis_result(
    raw_eml: bytes,
):

    # Один реальный полный анализ
    # на весь test module.
    #
    # Не вызываем тяжёлые модели
    # повторно в каждом тесте.
    return analyze_email(
        raw_eml
    )


def test_collector_keeps_email_as_single_eml_artifact() -> None:
    """
    Collection Module не должен
    вытаскивать внутренние PDF.

    В NormalizedEmailEvent передаётся
    только исходный EML.
    """

    event = build_email_event(
        fixture_path=(
            FIXTURE_PATH
        ),

        corporate_domain=(
            "company.test"
        ),
    )

    assert (
        event["channel"]
        == "email"
    )

    assert (
        len(
            event["artifacts"]
        )
        == 1
    )

    artifact = (
        event["artifacts"][0]
    )

    assert (
        artifact["type"]
        == "eml"
    )

    assert (
        artifact["filename"]
        == (
            "legitimate_with_multiple_attachments.eml"
        )
    )


def test_eml_parser_extracts_three_attachments(
    raw_eml: bytes,
) -> None:

    parsed = parse_eml_bytes(
        raw_eml
    )

    assert (
        parsed.attachment_count
        == 3
    )

    assert (
        len(
            parsed.attachments
        )
        == 3
    )

    extensions = sorted(
        item.extension
        for item
        in parsed.attachments
    )

    assert extensions == [
        "pdf",
        "pdf",
        "txt",
    ]


def test_eml_parser_keeps_three_payloads_in_memory(
    raw_eml: bytes,
) -> None:

    payloads = (
        parse_eml_attachment_payloads(
            raw_eml
        )
    )

    assert (
        len(
            payloads
        )
        == 3
    )

    assert all(
        isinstance(
            item.payload,
            bytes,
        )
        for item
        in payloads
    )

    assert all(
        len(
            item.payload
        )
        > 0
        for item
        in payloads
    )


def test_only_two_real_pdf_attachments_are_analyzed(
    raw_eml: bytes,
) -> None:

    payloads = (
        parse_eml_attachment_payloads(
            raw_eml
        )
    )

    pdf_results = (
        analyze_pdf_email_attachments(
            payloads
        )
    )

    assert (
        len(
            pdf_results
        )
        == 2
    )

    assert all(
        item.inspection.detected_type
        == "pdf"
        for item
        in pdf_results
    )


def test_full_email_analysis_has_three_attachments_and_two_pdf_results(
    analysis_result,
) -> None:

    assert (
        analysis_result.attachment_count
        == 3
    )

    assert (
        analysis_result.pdf_attachment_count
        == 2
    )

    assert (
        len(
            analysis_result
            .pdf_attachment_analyses
        )
        == 2
    )


def test_attachment_score_uses_strongest_attachment_signal(
    analysis_result,
) -> None:

    metadata_score = min(
        sum(
            item.score
            for item
            in analysis_result
            .attachment_evidence
        ),
        100,
    )

    pdf_score = max(
        (
            item.score
            for item
            in analysis_result
            .pdf_attachment_analyses
        ),
        default=0,
    )

    assert (
        analysis_result.attachment_score
        == max(
            metadata_score,
            pdf_score,
        )
    )


def test_synthetic_suspicious_pdf_has_detectable_signal(
    analysis_result,
) -> None:
    """
    Не фиксируем конкретный risk score.

    Проверяем только, что хотя бы
    один из двух synthetic PDF
    дал аналитический сигнал.
    """

    results = (
        analysis_result
        .pdf_attachment_analyses
    )

    assert any(
        (
            item.score > 0
            or item.has_javascript
            or item.structural_score > 0
            or item.text_score > 0
        )
        for item
        in results
    )


def test_email_analysis_is_saved_privacy_safe(
    analysis_result,
) -> None:

    with Session(
        bind=test_engine
    ) as database:

        database.query(
            EmailAnalysisRecord
        ).delete()

        database.commit()

        record = (
            save_email_analysis(
                result=analysis_result,
                database=database,
            )
        )

        assert (
            record.attachment_count
            == 3
        )

        assert (
            len(
                record.attachment_results
            )
            == 3
        )

        pdf_results = [
            item
            for item
            in record.attachment_results
            if "pdf_analysis"
            in item
        ]

        assert (
            len(
                pdf_results
            )
            == 2
        )

        stored_text = str(
            record.attachment_results
        ).lower()

        # Имена файлов не сохраняются.
        assert (
            "meeting_agenda.pdf"
            not in stored_text
        )

        assert (
            "security_notice.pdf"
            not in stored_text
        )

        assert (
            "notes.txt"
            not in stored_text
        )

        # Исходный текст suspicious PDF
        # также не сохраняется.
        assert (
            "password"
            not in stored_text
        )

        assert (
            "urgent security"
            not in stored_text
        )


def test_each_saved_attachment_has_only_safe_metadata(
    analysis_result,
) -> None:

    with Session(
        bind=test_engine
    ) as database:

        database.query(
            EmailAnalysisRecord
        ).delete()

        database.commit()

        record = (
            save_email_analysis(
                result=analysis_result,
                database=database,
            )
        )

        for item in (
            record.attachment_results
        ):

            assert (
                "extension"
                in item
            )

            assert (
                "content_type"
                in item
            )

            assert (
                "size_bytes"
                in item
            )

            assert (
                "sha256"
                in item
            )

            assert (
                "filename"
                not in item
            )

            assert (
                "payload"
                not in item
            )

            assert (
                "raw_text"
                not in item
            )