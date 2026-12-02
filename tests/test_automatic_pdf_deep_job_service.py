from __future__ import annotations

import hashlib

import pytest

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.db.base import Base
from app.db.models.analysis import (
    AnalysisJobRecord,
    FileAnalysisRecord,
)
from app.services.analysis_job_service import (
    create_analysis_job,
)
from app.services.automatic_messenger_analysis_job_service import (
    SYSTEM_AUTOMATION_OWNER_SESSION_ID,
)
from app.services.automatic_pdf_deep_job_service import (
    prepare_automatic_pdf_deep_job,
)


@pytest.fixture()
def database():
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={
            "check_same_thread": False,
        },
    )

    Base.metadata.create_all(
        engine
    )

    with Session(
        bind=engine
    ) as database:
        yield database


def create_completed_automatic_pdf_job(
    database: Session,
) -> AnalysisJobRecord:
    """
    Создаёт минимальный корректный
    automatic PDF Fast result.

    FileAnalysisRecord сам не содержит
    job_id.

    Связь хранится через:
    AnalysisJobRecord.result_record_id
        ->
    FileAnalysisRecord.id
    """

    raw_pdf = (
        b"%PDF-1.4\n"
        b"synthetic automatic pdf\n"
        b"%%EOF"
    )

    digest = hashlib.sha256(
        raw_pdf
    ).hexdigest()

    job = create_analysis_job(
        database=database,

        owner_session_id=(
            SYSTEM_AUTOMATION_OWNER_SESSION_ID
        ),

        analysis_type="file",

        mode="automatic",
    )

    source = FileAnalysisRecord(
        file_sha256=digest,

        detected_type="pdf",

        extension=".pdf",

        size_bytes=len(
            raw_pdf
        ),

        extension_matches_content=True,

        page_count=1,

        extracted_text_length=(
            len(
                "synthetic automatic pdf"
            )
        ),

        has_extractable_text=True,

        analysis_limited=False,

        has_javascript=False,

        has_open_action=False,

        has_additional_actions=False,

        has_launch_action=False,

        embedded_file_count=0,

        structural_score=0,

        text_score=40,

        text_heuristic_score=10,

        text_nlp_status="available",

        text_nlp_score=40,

        text_nlp_phishing_probability=(
            0.55
        ),

        url_score=0,

        has_urls=False,

        url_count=0,

        final_score=40,

        risk_level="medium",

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

    job.status = "completed"

    job.progress = 100

    job.current_stage = (
        "Fast Analysis завершён"
    )

    job.result_record_id = (
        source.id
    )

    job.result_score = 40

    job.result_risk_level = (
        "medium"
    )

    database.commit()

    database.refresh(
        job
    )

    return job


def test_automatic_pdf_deep_job_is_created(
    database: Session,
) -> None:

    fast_job = (
        create_completed_automatic_pdf_job(
            database
        )
    )

    preparation = (
        prepare_automatic_pdf_deep_job(
            database=database,
            fast_job_id=fast_job.id,
        )
    )

    assert (
        preparation.created
        is True
    )

    deep_job = database.get(
        AnalysisJobRecord,
        preparation.job_id,
    )

    assert (
        deep_job
        is not None
    )

    assert (
        deep_job.analysis_type
        == "file"
    )

    assert (
        deep_job.mode
        == "deep"
    )

    assert (
        deep_job.status
        == "queued"
    )

    assert (
        deep_job.parent_job_id
        == fast_job.id
    )

    assert (
        deep_job.owner_session_id
        == SYSTEM_AUTOMATION_OWNER_SESSION_ID
    )

    assert (
        preparation.source_record_id
        == fast_job.result_record_id
    )


def test_same_fast_job_does_not_create_second_deep_job(
    database: Session,
) -> None:

    fast_job = (
        create_completed_automatic_pdf_job(
            database
        )
    )

    first = (
        prepare_automatic_pdf_deep_job(
            database=database,
            fast_job_id=fast_job.id,
        )
    )

    second = (
        prepare_automatic_pdf_deep_job(
            database=database,
            fast_job_id=fast_job.id,
        )
    )

    assert (
        first.created
        is True
    )

    assert (
        second.created
        is False
    )

    assert (
        first.job_id
        == second.job_id
    )


@pytest.mark.parametrize(
    "status",
    [
        "queued",
        "running",
        "failed",
    ],
)
def test_incomplete_automatic_fast_is_rejected(
    database: Session,
    status: str,
) -> None:

    fast_job = (
        create_completed_automatic_pdf_job(
            database
        )
    )

    fast_job.status = (
        status
    )

    database.commit()

    with pytest.raises(
        ValueError,
        match="завершённого",
    ):
        prepare_automatic_pdf_deep_job(
            database=database,
            fast_job_id=fast_job.id,
        )


def test_manual_fast_job_is_not_accepted(
    database: Session,
) -> None:

    fast_job = (
        create_completed_automatic_pdf_job(
            database
        )
    )

    fast_job.mode = "fast"

    database.commit()

    with pytest.raises(
        ValueError,
        match="automatic PDF Fast",
    ):
        prepare_automatic_pdf_deep_job(
            database=database,
            fast_job_id=fast_job.id,
        )