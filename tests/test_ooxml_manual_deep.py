from __future__ import annotations

import hashlib
import io
import zipfile

from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.analyzers.file.deep_document_schemas import (
    DeepDocumentNlpResult,
    DeepFragmentAnalysisResult,
)
from app.db.base import Base
from app.db.models.analysis import (
    AnalysisJobRecord,
    FileAnalysisRecord,
)
from app.db.models.deep_document_analysis import (
    DeepDocumentAnalysisRecord,
)
from app.services.analysis_job_service import (
    create_analysis_job,
)
from app.services.pdf_deep_job_preparation_service import (
    DeepJobRequestError,
    prepare_file_deep_job,
)
from app.services.pdf_deep_job_service import (
    run_file_deep_job,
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


OWNER = (
    "20000000-0000-0000-"
    "0000-000000000001"
)


def clear_database() -> None:

    with Session(
        bind=test_engine
    ) as database:

        database.query(
            DeepDocumentAnalysisRecord
        ).delete()

        database.query(
            FileAnalysisRecord
        ).delete()

        database.query(
            AnalysisJobRecord
        ).delete()

        database.commit()


def _build_zip(
    entries: dict[
        str,
        str,
    ],
) -> bytes:

    buffer = io.BytesIO()

    with zipfile.ZipFile(
        buffer,
        mode="w",
        compression=(
            zipfile.ZIP_DEFLATED
        ),
    ) as archive:

        for name, content in entries.items():

            archive.writestr(
                name,
                content.encode(
                    "utf-8"
                ),
            )

    return buffer.getvalue()


def _docx() -> bytes:

    return _build_zip(
        {
            "[Content_Types].xml": (
                "<Types/>"
            ),

            "word/document.xml": (
                """
                <w:document
                    xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
                    <w:body>
                        <w:p>
                            <w:r>
                                <w:t>
                                    Подтвердите учётную запись.
                                </w:t>
                            </w:r>
                        </w:p>
                    </w:body>
                </w:document>
                """
            ),
        }
    )


def _xlsx() -> bytes:

    return _build_zip(
        {
            "[Content_Types].xml": (
                "<Types/>"
            ),

            "xl/workbook.xml": (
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
                """
            ),

            "xl/sharedStrings.xml": (
                """
                <sst
                    xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
                    <si>
                        <t>
                            Срочно подтвердите пароль.
                        </t>
                    </si>
                </sst>
                """
            ),

            "xl/worksheets/sheet1.xml": (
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
                """
            ),
        }
    )


def _create_fast_source(
    *,
    raw_file: bytes,
    detected_type: str,
) -> tuple[
    str,
    str,
]:

    digest = (
        hashlib.sha256(
            raw_file
        )
        .hexdigest()
    )

    with Session(
        bind=test_engine
    ) as database:

        source = FileAnalysisRecord(
            file_sha256=digest,

            detected_type=(
                detected_type
            ),

            extension=(
                detected_type
            ),

            size_bytes=len(
                raw_file
            ),

            extension_matches_content=True,

            page_count=0,

            extracted_text_length=50,

            has_extractable_text=True,

            analysis_limited=False,

            has_javascript=False,
            has_open_action=False,
            has_additional_actions=False,
            has_launch_action=False,

            embedded_file_count=0,

            structural_score=0,
            text_score=40,

            text_heuristic_score=20,

            text_nlp_status="available",

            text_nlp_score=40,

            text_nlp_phishing_probability=(
                0.60
            ),

            url_score=0,

            has_urls=False,
            url_count=0,

            final_score=40,

            risk_level="medium",

            verdict="SUSPICIOUS",

            analyzer_version="test",

            structural_evidence=[],
            text_evidence=[],
            nlp_categories=[],
            url_results=[],
        )

        database.add(
            source
        )

        database.flush()

        job = create_analysis_job(
            database=database,

            owner_session_id=(
                OWNER
            ),

            analysis_type="file",

            mode="fast",
        )

        job.status = "completed"

        job.progress = 100

        job.result_record_id = (
            source.id
        )

        job.result_score = 40

        job.result_risk_level = (
            "medium"
        )

        database.commit()

        return (
            job.id,
            source.id,
        )


def _fake_deep_result(
    text: str,
) -> DeepDocumentNlpResult:

    length = max(
        len(
            text
        ),
        1,
    )

    return DeepDocumentNlpResult(
        status="available",

        model_name="test-model",

        phishing_probability=0.61,

        phishing_probability_percent=61.0,

        strongest_fragment_probability=(
            0.61
        ),

        strongest_fragment_probability_percent=(
            61.0
        ),

        phishing_threshold=0.60,

        strong_fragment_threshold=0.80,

        risk_score=42,

        decision="uncertain",

        predicted_phishing=False,

        supporting_fragment_count=1,

        strong_fragment_count=0,

        uncertain_fragment_count=0,

        aggregation_method="test",

        original_text_length=(
            len(
                text
            )
        ),

        candidate_fragment_count=1,

        selected_fragment_count=1,

        selection_limited=False,

        fragments=[
            DeepFragmentAnalysisResult(
                position_label=(
                    "Весь документ"
                ),

                source=(
                    "representative"
                ),

                start=0,

                end=length,

                phishing_probability=0.61,

                phishing_probability_percent=(
                    61.0
                ),

                risk_score=42,

                predicted_phishing=False,
            )
        ],

        inference_seconds=0.01,

        message="test",
    )


def test_manual_docx_deep_completes(
    monkeypatch,
) -> None:

    clear_database()

    raw_file = _docx()

    (
        parent_job_id,
        source_record_id,
    ) = _create_fast_source(
        raw_file=raw_file,
        detected_type="docx",
    )

    with Session(
        bind=test_engine
    ) as database:

        prepared = (
            prepare_file_deep_job(
                database=database,

                owner_session_id=(
                    OWNER
                ),

                parent_job_id=(
                    parent_job_id
                ),

                raw_file=(
                    raw_file
                ),
            )
        )

        deep_job_id = (
            prepared.job.id
        )

    monkeypatch.setattr(
        (
            "app.services."
            "pdf_deep_job_service."
            "analyze_document_with_deep_nlp"
        ),

        _fake_deep_result,
    )

    status = run_file_deep_job(
        bind=test_engine,

        job_id=(
            deep_job_id
        ),

        raw_file=(
            raw_file
        ),

        filename=(
            "document.docx"
        ),

        source_record_id=(
            source_record_id
        ),
    )

    assert status == "completed"

    with Session(
        bind=test_engine
    ) as database:

        job = database.get(
            AnalysisJobRecord,
            deep_job_id,
        )

        assert job is not None

        assert (
            job.status
            == "completed"
        )

        record = database.get(
            DeepDocumentAnalysisRecord,
            job.result_record_id,
        )

        assert record is not None

        assert (
            record.decision
            == "uncertain"
        )

        assert (
            record.risk_score
            == 42
        )

        assert (
            record.extracted_text_length
            > 0
        )


def test_manual_xlsx_deep_completes(
    monkeypatch,
) -> None:

    clear_database()

    raw_file = _xlsx()

    (
        parent_job_id,
        source_record_id,
    ) = _create_fast_source(
        raw_file=raw_file,
        detected_type="xlsx",
    )

    with Session(
        bind=test_engine
    ) as database:

        prepared = (
            prepare_file_deep_job(
                database=database,

                owner_session_id=(
                    OWNER
                ),

                parent_job_id=(
                    parent_job_id
                ),

                raw_file=(
                    raw_file
                ),
            )
        )

        deep_job_id = (
            prepared.job.id
        )

    monkeypatch.setattr(
        (
            "app.services."
            "pdf_deep_job_service."
            "analyze_document_with_deep_nlp"
        ),

        _fake_deep_result,
    )

    status = run_file_deep_job(
        bind=test_engine,

        job_id=(
            deep_job_id
        ),

        raw_file=(
            raw_file
        ),

        filename=(
            "table.xlsx"
        ),

        source_record_id=(
            source_record_id
        ),
    )

    assert status == "completed"

    with Session(
        bind=test_engine
    ) as database:

        job = database.get(
            AnalysisJobRecord,
            deep_job_id,
        )

        assert job is not None

        assert (
            job.status
            == "completed"
        )

        record = database.get(
            DeepDocumentAnalysisRecord,
            job.result_record_id,
        )

        assert record is not None

        assert (
            record.risk_score
            == 42
        )


def test_manual_deep_rejects_different_document() -> None:

    clear_database()

    raw_file = _docx()

    (
        parent_job_id,
        _,
    ) = _create_fast_source(
        raw_file=raw_file,
        detected_type="docx",
    )

    with Session(
        bind=test_engine
    ) as database:

        try:

            prepare_file_deep_job(
                database=database,

                owner_session_id=(
                    OWNER
                ),

                parent_job_id=(
                    parent_job_id
                ),

                raw_file=(
                    raw_file
                    + b"different"
                ),
            )

        except DeepJobRequestError:
            pass

        else:
            raise AssertionError(
                "Different document must "
                "be rejected by SHA-256."
            )
