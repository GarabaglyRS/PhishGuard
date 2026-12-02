from __future__ import annotations

import hashlib
import io
import zipfile

from datetime import (
    datetime,
    timezone,
)
from pathlib import Path

from sqlalchemy import (
    create_engine,
)
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.db.models.analysis import (
    AnalysisJobRecord,
    FileAnalysisRecord,
    utc_now,
)
from app.db.models.deep_document_analysis import (
    DeepDocumentAnalysisRecord,
)
from app.db.models.security_event import (
    SecurityEventRecord,
)
from app.intake.schemas import (
    parse_normalized_event,
)
from app.services.automatic_messenger_artifact_service import (
    ResolvedMessengerDocumentArtifact,
    resolve_messenger_document_artifact,
)
from app.services.automatic_messenger_file_analysis_job_service import (
    build_messenger_file_artifact_payload,
    prepare_automatic_messenger_file_job,
    run_automatic_messenger_file_job,
)
from app.services.automatic_messenger_analysis_job_service import (
    SYSTEM_AUTOMATION_OWNER_SESSION_ID,
)
from app.services.automatic_pdf_deep_job_service import (
    prepare_automatic_file_deep_job,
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
            DeepDocumentAnalysisRecord
        ).delete()

        database.query(
            FileAnalysisRecord
        ).delete()

        database.query(
            SecurityEventRecord
        ).delete()

        database.query(
            AnalysisJobRecord
        ).delete()

        database.commit()


def _build_ooxml(
    *,
    document_type: str,
    text: str,
) -> bytes:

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

        if (
            document_type
            == "docx"
        ):

            archive.writestr(
                "word/document.xml",

                f"""
                <w:document
                    xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
                    <w:body>
                        <w:p>
                            <w:r>
                                <w:t>
                                    {text}
                                </w:t>
                            </w:r>
                        </w:p>
                    </w:body>
                </w:document>
                """,
            )

        else:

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

                f"""
                <sst
                    xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
                    <si>
                        <t>
                            {text}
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

    return (
        buffer.getvalue()
    )


def _event(
    *,
    event_id: str,
    document_type: str,
    filename: str,
    raw_file: bytes,
):

    return (
        parse_normalized_event(
            {
                "schema_version": "1.0",

                "event_id": (
                    event_id
                ),

                "channel": (
                    "corporate_messenger"
                ),

                "source_system": (
                    "test_messenger"
                ),

                "event_type": (
                    "message"
                ),

                "occurred_at": (
                    "2026-09-30T12:00:00+00:00"
                ),

                "sender": {
                    "id": "sender-1",

                    "is_external": False,
                },

                "recipients": [
                    {
                        "id": "recipient-1",

                        "is_external": False,
                    }
                ],

                "context": {
                    "conversation_id": (
                        "conv-1"
                    ),

                    "previous_interaction_count": 1,

                    "days_since_last_interaction": 1,

                    "is_group_chat": False,
                },

                "payload": {
                    "format": "text",

                    "text": None,
                },

                "artifacts": [
                    {
                        "artifact_id": (
                            "11111111-1111-4111-"
                            "8111-111111111111"
                        ),

                        "type": (
                            document_type
                        ),

                        "ref": (
                            "collector://messenger/"
                            + filename
                        ),

                        "filename": (
                            filename
                        ),

                        "content_type": (
                            "application/octet-stream"
                        ),

                        "sha256": (
                            hashlib.sha256(
                                raw_file
                            ).hexdigest()
                        ),

                        "size_bytes": len(
                            raw_file
                        ),
                    }
                ],
            }
        )
    )


def _security_event(
    *,
    event_id: str,
) -> SecurityEventRecord:

    return (
        SecurityEventRecord(
            event_id=(
                event_id
            ),

            schema_version="1.0",

            channel=(
                "corporate_messenger"
            ),

            source_system=(
                "test_messenger"
            ),

            event_type="message",

            occurred_at=(
                datetime.now(
                    timezone.utc
                )
            ),

            sender_is_external=False,

            recipient_count=1,

            artifact_count=1,

            processing_status="routed",

            routing_status=(
                "analysis_required"
            ),

            routing_risk_score=30,

            routing_reasons=[],

            deep_triggered=False,

            deep_trigger_reasons=[],

            decision_reasons=[],
        )
    )


def test_docx_resolver_reads_fixture(
    monkeypatch,
    tmp_path: Path,
) -> None:

    raw_file = _build_ooxml(
        document_type="docx",

        text="Internal report",
    )

    path = (
        tmp_path
        / "attachment.docx"
    )

    path.write_bytes(
        raw_file
    )

    monkeypatch.setattr(
        (
            "app.services."
            "automatic_messenger_artifact_service."
            "MESSENGER_FIXTURE_DIR"
        ),

        tmp_path.resolve(),
    )

    result = (
        resolve_messenger_document_artifact(
            artifact={
                "type": "docx",

                "ref": (
                    "collector://messenger/"
                    "attachment.docx"
                ),

                "filename": (
                    "attachment.docx"
                ),

                "sha256": (
                    hashlib.sha256(
                        raw_file
                    ).hexdigest()
                ),

                "size_bytes": len(
                    raw_file
                ),
            }
        )
    )

    assert (
        result.raw_file
        == raw_file
    )

    assert (
        result.detected_type
        == "docx"
    )


def test_automatic_docx_medium_runs_deep_and_soc_review(
    monkeypatch,
) -> None:

    clear_database()

    raw_file = (
        _build_ooxml(
            document_type="docx",

            text=(
                "Подтвердите корпоративную "
                "учётную запись."
            ),
        )
    )

    event_id = (
        "22222222-2222-4222-"
        "8222-222222222222"
    )

    event = _event(
        event_id=event_id,

        document_type="docx",

        filename=(
            "attachment.docx"
        ),

        raw_file=(
            raw_file
        ),
    )

    with Session(
        bind=test_engine
    ) as database:

        record = _security_event(
            event_id=(
                event_id
            )
        )

        database.add(
            record
        )

        database.commit()

        database.refresh(
            record
        )

        preparation = (
            prepare_automatic_messenger_file_job(
                database=database,

                security_event=(
                    record
                ),

                event=(
                    event
                ),
            )
        )

        security_event_id = (
            record.id
        )

        job_id = (
            preparation.job_id
        )

    monkeypatch.setattr(
        (
            "app.services."
            "automatic_messenger_file_analysis_job_service."
            "resolve_messenger_document_artifact"
        ),

        lambda *, artifact: (
            ResolvedMessengerDocumentArtifact(
                raw_file=(
                    raw_file
                ),

                filename=(
                    "attachment.docx"
                ),

                sha256=(
                    hashlib.sha256(
                        raw_file
                    ).hexdigest()
                ),

                size_bytes=len(
                    raw_file
                ),

                detected_type="docx",
            )
        ),
    )

    def fake_fast_job(
        *,
        bind,
        job_id: str,
        raw_file: bytes,
        filename: str,
    ) -> None:

        with Session(
            bind=bind
        ) as database:

            job = database.get(
                AnalysisJobRecord,
                job_id,
            )

            source = (
                FileAnalysisRecord(
                    file_sha256=(
                        hashlib.sha256(
                            raw_file
                        ).hexdigest()
                    ),

                    detected_type="docx",

                    extension=".docx",

                    size_bytes=len(
                        raw_file
                    ),

                    extension_matches_content=True,

                    page_count=0,

                    extracted_text_length=100,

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

                    text_nlp_phishing_probability=0.60,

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
            )

            database.add(
                source
            )

            database.flush()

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

    monkeypatch.setattr(
        (
            "app.services."
            "automatic_messenger_file_analysis_job_service."
            "run_file_fast_job"
        ),

        fake_fast_job,
    )

    def fake_deep_job(
        *,
        bind,
        job_id: str,
        raw_file: bytes,
        filename: str,
        source_record_id: str,
    ) -> str:

        with Session(
            bind=bind
        ) as database:

            job = database.get(
                AnalysisJobRecord,
                job_id,
            )

            source = database.get(
                FileAnalysisRecord,
                source_record_id,
            )

            result = (
                DeepDocumentAnalysisRecord(
                    job_id=(
                        job.id
                    ),

                    parent_job_id=(
                        job.parent_job_id
                    ),

                    source_analysis_type=(
                        "file"
                    ),

                    source_record_id=(
                        source.id
                    ),

                    file_sha256=(
                        source.file_sha256
                    ),

                    source_size_bytes=(
                        source.size_bytes
                    ),

                    analyzer_version=(
                        "test"
                    ),

                    model_name=(
                        "test-model"
                    ),

                    status="available",

                    decision="uncertain",

                    risk_score=41,

                    document_phishing_probability=0.603,

                    strongest_fragment_probability=0.603,

                    phishing_threshold=0.60,

                    strong_fragment_threshold=0.80,

                    aggregation_method=(
                        "test"
                    ),
                )
            )

            database.add(
                result
            )

            database.flush()

            job.status = "completed"

            job.progress = 100

            job.result_record_id = (
                result.id
            )

            job.result_score = 41

            job.completed_at = (
                utc_now()
            )

            database.commit()

        return "completed"

    monkeypatch.setattr(
        (
            "app.services."
            "automatic_messenger_file_analysis_job_service."
            "run_file_deep_job"
        ),

        fake_deep_job,
    )

    artifact_payload = (
        build_messenger_file_artifact_payload(
            event
        )
    )

    run_automatic_messenger_file_job(
        bind=test_engine,

        security_event_id=(
            security_event_id
        ),

        job_id=(
            job_id
        ),

        artifact=(
            artifact_payload
        ),
    )

    with Session(
        bind=test_engine
    ) as database:

        record = database.get(
            SecurityEventRecord,
            security_event_id,
        )

        assert record is not None

        assert (
            record.fast_risk_score
            == 40
        )

        assert (
            record.deep_triggered
            is True
        )

        assert (
            record.processing_status
            == "deep_completed"
        )

        assert (
            record.decision
            == "soc_review"
        )

        assert (
            record
            .decision_reasons[0]["code"]
            == "deep_uncertain"
        )

        deep_jobs = (
            database.query(
                AnalysisJobRecord
            )
            .filter(
                AnalysisJobRecord.mode
                == "deep"
            )
            .all()
        )

        assert len(
            deep_jobs
        ) == 1


def test_generic_auto_deep_preparation_accepts_docx() -> None:

    clear_database()

    raw_file = _build_ooxml(
        document_type="docx",

        text="test",
    )

    with Session(
        bind=test_engine
    ) as database:

        source = (
            FileAnalysisRecord(
                file_sha256=(
                    hashlib.sha256(
                        raw_file
                    ).hexdigest()
                ),

                detected_type="docx",

                extension=".docx",

                size_bytes=len(
                    raw_file
                ),

                extension_matches_content=True,

                page_count=0,

                extracted_text_length=4,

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

                text_nlp_phishing_probability=0.60,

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
        )

        database.add(
            source
        )

        database.flush()

        job = (
            AnalysisJobRecord(
                owner_session_id=(
                    SYSTEM_AUTOMATION_OWNER_SESSION_ID
                ),

                analysis_type="file",

                mode="automatic",

                status="completed",

                progress=100,

                current_stage="done",

                result_record_id=(
                    source.id
                ),

                result_score=40,

                result_risk_level=(
                    "medium"
                ),
            )
        )

        database.add(
            job
        )

        database.commit()

        database.refresh(
            job
        )

        preparation = (
            prepare_automatic_file_deep_job(
                database=database,

                fast_job_id=(
                    job.id
                ),
            )
        )

        assert (
            preparation.created
            is True
        )

        assert (
            preparation.detected_type
            == "docx"
        )