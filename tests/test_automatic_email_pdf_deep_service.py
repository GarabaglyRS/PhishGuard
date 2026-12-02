from __future__ import annotations

import hashlib

from sqlalchemy import create_engine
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
from app.services.analysis_job_service import (
    create_analysis_job,
)
from app.services.automatic_email_pdf_attachment_job_service import (
    AutomaticEmailPdfAttachmentJob,
)
from app.services.automatic_email_pdf_deep_service import (
    run_automatic_email_pdf_deep_jobs,
)
from app.services.automatic_messenger_analysis_job_service import (
    SYSTEM_AUTOMATION_OWNER_SESSION_ID,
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


def create_email_pdf_fast(
    *,
    structural_score: int,
    text_score: int,
    nlp_score: int,
    nlp_probability: float,
    final_score: int,
    risk_level: str,
) -> tuple[
    str,
    AutomaticEmailPdfAttachmentJob,
]:

    raw_pdf = (
        b"%PDF-1.4\n"
        b"synthetic email pdf\n"
        b"%%EOF"
    )

    sha256 = hashlib.sha256(
        raw_pdf
    ).hexdigest()

    with Session(
        bind=test_engine
    ) as database:

        security_event = (
            SecurityEventRecord(
                event_id=(
                    "91111111-1111-4111-"
                    "8111-111111111111"
                ),

                channel="email",

                source_system=(
                    "mail_collector_test"
                ),

                occurred_at=utc_now(),

                sender_is_external=True,

                recipient_count=1,

                artifact_count=1,

                routing_status=(
                    "not_applicable"
                ),

                processing_status=(
                    "fast_completed"
                ),
            )
        )

        database.add(
            security_event
        )

        database.commit()

        email_job = create_analysis_job(
            database=database,

            owner_session_id=(
                SYSTEM_AUTOMATION_OWNER_SESSION_ID
            ),

            analysis_type="email",

            mode="automatic",
        )

        fast_job = create_analysis_job(
            database=database,

            owner_session_id=(
                SYSTEM_AUTOMATION_OWNER_SESSION_ID
            ),

            analysis_type="file",

            mode="automatic",

            parent_job_id=(
                email_job.id
            ),
        )

        source = FileAnalysisRecord(
            file_sha256=sha256,

            detected_type="pdf",

            extension=".pdf",

            size_bytes=len(
                raw_pdf
            ),

            extension_matches_content=True,

            page_count=1,

            extracted_text_length=50,

            has_extractable_text=True,

            analysis_limited=False,

            has_javascript=False,

            has_open_action=False,

            has_additional_actions=False,

            has_launch_action=False,

            embedded_file_count=0,

            structural_score=(
                structural_score
            ),

            text_score=(
                text_score
            ),

            text_heuristic_score=10,

            text_nlp_status="available",

            text_nlp_score=(
                nlp_score
            ),

            text_nlp_phishing_probability=(
                nlp_probability
            ),

            url_score=0,

            has_urls=False,

            url_count=0,

            final_score=(
                final_score
            ),

            risk_level=(
                risk_level
            ),

            verdict="suspicious",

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

        fast_job.status = "completed"

        fast_job.progress = 100

        fast_job.result_record_id = (
            source.id
        )

        fast_job.result_score = (
            final_score
        )

        fast_job.result_risk_level = (
            risk_level
        )

        security_event.primary_analysis_job_id = (
            email_job.id
        )

        database.commit()

        return (
            security_event.id,

            AutomaticEmailPdfAttachmentJob(
                attachment_sha256=sha256,

                size_bytes=len(
                    raw_pdf
                ),

                safe_filename=(
                    "synthetic.pdf"
                ),

                raw_pdf=raw_pdf,

                fast_job_id=(
                    fast_job.id
                ),

                fast_record_id=(
                    source.id
                ),

                fast_score=(
                    final_score
                ),

                fast_risk_level=(
                    risk_level
                ),

                created=True,
            ),
        )


def test_medium_email_pdf_triggers_deep(
    monkeypatch,
) -> None:

    clear_database()

    (
        security_event_id,
        attachment,
    ) = create_email_pdf_fast(
        structural_score=0,

        text_score=40,

        nlp_score=40,

        nlp_probability=0.55,

        final_score=40,

        risk_level="medium",
    )

    def fake_run_pdf_deep_job(
        *,
        bind,
        job_id: str,
        raw_pdf: bytes,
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

            assert job is not None
            assert job.parent_job_id is not None

            source = database.get(
                FileAnalysisRecord,
                source_record_id,
            )

            assert source is not None

            result = (
                DeepDocumentAnalysisRecord(
                    job_id=job.id,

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
                        "test-deep"
                    ),

                    model_name="test-model",

                    status="available",

                    decision="uncertain",

                    risk_score=41,

                    document_phishing_probability=(
                        0.603
                    ),

                    strongest_fragment_probability=(
                        0.603
                    ),

                    phishing_threshold=0.60,

                    strong_fragment_threshold=(
                        0.80
                    ),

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

            job.current_stage = (
                "Глубокий анализ завершён"
            )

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
            "automatic_email_pdf_deep_service."
            "run_pdf_deep_job"
        ),

        fake_run_pdf_deep_job,
    )

    summary = (
        run_automatic_email_pdf_deep_jobs(
            bind=test_engine,

            security_event_id=(
                security_event_id
            ),

            attachments=[
                attachment
            ],
        )
    )

    assert (
        summary.deep_triggered
        is True
    )

    assert (
        summary.deep_status
        == "completed"
    )

    assert (
        summary.deep_decision
        == "uncertain"
    )

    assert (
        summary.deep_job_count
        == 1
    )

    assert (
        summary.deep_completed_count
        == 1
    )

    assert (
        summary.deep_failed_count
        == 0
    )

    assert (
        summary.attachment_fast_scores
        == [40]
    )

    with Session(
        bind=test_engine
    ) as database:

        event = database.get(
            SecurityEventRecord,
            security_event_id,
        )

        assert event is not None

        assert (
            event.deep_triggered
            is True
        )

        assert (
            event.processing_status
            == "deep_completed"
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

        assert (
            deep_jobs[0].status
            == "completed"
        )


def test_decisive_pdf_signal_does_not_start_deep() -> None:

    clear_database()

    (
        security_event_id,
        attachment,
    ) = create_email_pdf_fast(
        structural_score=60,

        text_score=0,

        nlp_score=0,

        nlp_probability=0.10,

        final_score=60,

        risk_level="high",
    )

    summary = (
        run_automatic_email_pdf_deep_jobs(
            bind=test_engine,

            security_event_id=(
                security_event_id
            ),

            attachments=[
                attachment
            ],
        )
    )

    assert (
        summary.deep_triggered
        is False
    )

    assert (
        summary.decisive_fast_signal
        is True
    )

    assert (
        summary.attachment_fast_scores
        == [60]
    )

    with Session(
        bind=test_engine
    ) as database:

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

        assert deep_jobs == []