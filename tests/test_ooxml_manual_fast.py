from __future__ import annotations

import io
import zipfile

from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.db.models.analysis import (
    AnalysisJobRecord,
    FileAnalysisRecord,
)
from app.services.analysis_job_service import (
    create_analysis_job,
)
from app.services.file_analysis_job_service import (
    run_file_fast_job,
)
from app.services.file_analysis_service import (
    analyze_and_store_file,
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


def _docx_bytes() -> bytes:

    buffer = io.BytesIO()

    with zipfile.ZipFile(
        buffer,
        mode="w",
        compression=zipfile.ZIP_DEFLATED,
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
                                Внутренний отчёт отдела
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


def test_docx_can_be_saved_privacy_safe(
    monkeypatch,
) -> None:

    from app.analyzers.file import (
        ooxml_analyzer,
    )

    original = (
        ooxml_analyzer
        .analyze_document_text
    )

    # Используем реальный analyzer в этом
    # integration test; monkeypatch здесь
    # только фиксирует, что импорт доступен.
    assert original is not None

    with Session(
        bind=test_engine
    ) as database:

        result = (
            analyze_and_store_file(
                raw_file=(
                    _docx_bytes()
                ),

                filename=(
                    "secret-name.docx"
                ),

                database=database,
            )
        )

        assert (
            result.analysis_id
            is not None
        )

        record = database.get(
            FileAnalysisRecord,
            result.analysis_id,
        )

        assert record is not None

        assert (
            record.detected_type
            == "docx"
        )

        stored = str(
            {
                "evidence": (
                    record
                    .structural_evidence
                ),

                "text": (
                    record
                    .text_evidence
                ),

                "urls": (
                    record
                    .url_results
                ),
            }
        )

        assert (
            "Внутренний отчёт отдела"
            not in stored
        )

        assert (
            "secret-name.docx"
            not in stored
        )


def test_docx_manual_fast_job_completes() -> None:

    with Session(
        bind=test_engine
    ) as database:

        job = create_analysis_job(
            database=database,

            owner_session_id=(
                "10000000-0000-0000-"
                "0000-000000000001"
            ),

            analysis_type="file",

            mode="fast",
        )

        job_id = (
            job.id
        )

    run_file_fast_job(
        bind=test_engine,

        job_id=(
            job_id
        ),

        raw_file=(
            _docx_bytes()
        ),

        filename=(
            "report.docx"
        ),
    )

    with Session(
        bind=test_engine
    ) as database:

        job = database.get(
            AnalysisJobRecord,
            job_id,
        )

        assert job is not None

        assert (
            job.status
            == "completed"
        )

        assert (
            job.result_record_id
            is not None
        )

        record = database.get(
            FileAnalysisRecord,
            job.result_record_id,
        )

        assert record is not None

        assert (
            record.detected_type
            == "docx"
        )
