from __future__ import annotations

from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.analyzers.email.analyzer import (
    analyze_email,
)
from app.db.base import Base
from app.db.models.analysis import (
    AnalysisJobRecord,
    FileAnalysisRecord,
)
from app.services.analysis_job_service import (
    create_analysis_job,
)
from app.services.automatic_email_pdf_attachment_job_service import (
    prepare_automatic_email_pdf_attachment_jobs,
)


PROJECT_ROOT = (
    Path(__file__)
    .resolve()
    .parents[1]
)


FIXTURE_PATH = (
    PROJECT_ROOT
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


def clear_database() -> None:

    with Session(
        bind=test_engine
    ) as database:

        database.query(
            FileAnalysisRecord
        ).delete()

        database.query(
            AnalysisJobRecord
        ).delete()

        database.commit()


def test_email_pdf_attachments_become_separate_fast_jobs() -> None:

    clear_database()

    raw_eml = (
        FIXTURE_PATH.read_bytes()
    )

    email_result = (
        analyze_email(
            raw_eml
        )
    )

    assert (
        email_result.pdf_attachment_count
        == 2
    )

    with Session(
        bind=test_engine
    ) as database:

        email_job = create_analysis_job(
            database=database,

            owner_session_id=(
                "00000000-0000-0000-"
                "0000-000000000001"
            ),

            analysis_type="email",

            mode="automatic",
        )

        prepared = (
            prepare_automatic_email_pdf_attachment_jobs(
                database=database,

                email_job_id=(
                    email_job.id
                ),

                raw_eml=raw_eml,

                email_result=(
                    email_result
                ),
            )
        )

        assert len(
            prepared
        ) == 2

        assert all(
            item.created
            for item
            in prepared
        )

        child_jobs = (
            database.query(
                AnalysisJobRecord
            )
            .filter(
                AnalysisJobRecord.parent_job_id
                == email_job.id
            )
            .filter(
                AnalysisJobRecord.analysis_type
                == "file"
            )
            .filter(
                AnalysisJobRecord.mode
                == "automatic"
            )
            .all()
        )

        assert len(
            child_jobs
        ) == 2

        for child_job in child_jobs:

            assert (
                child_job.status
                == "completed"
            )

            assert (
                child_job.result_record_id
                is not None
            )

            source = database.get(
                FileAnalysisRecord,
                child_job.result_record_id,
            )

            assert source is not None

            assert (
                source.detected_type
                == "pdf"
            )

            assert (
                source.file_sha256
                in {
                    item.inspection.sha256
                    for item
                    in email_result
                    .pdf_attachment_analyses
                }
            )


def test_email_pdf_attachment_jobs_are_idempotent() -> None:

    clear_database()

    raw_eml = (
        FIXTURE_PATH.read_bytes()
    )

    email_result = (
        analyze_email(
            raw_eml
        )
    )

    with Session(
        bind=test_engine
    ) as database:

        email_job = create_analysis_job(
            database=database,

            owner_session_id=(
                "00000000-0000-0000-"
                "0000-000000000001"
            ),

            analysis_type="email",

            mode="automatic",
        )

        first = (
            prepare_automatic_email_pdf_attachment_jobs(
                database=database,

                email_job_id=(
                    email_job.id
                ),

                raw_eml=raw_eml,

                email_result=(
                    email_result
                ),
            )
        )

        second = (
            prepare_automatic_email_pdf_attachment_jobs(
                database=database,

                email_job_id=(
                    email_job.id
                ),

                raw_eml=raw_eml,

                email_result=(
                    email_result
                ),
            )
        )

        assert len(first) == 2
        assert len(second) == 2

        assert all(
            item.created
            for item
            in first
        )

        assert all(
            not item.created
            for item
            in second
        )

        assert {
            item.fast_job_id
            for item in first
        } == {
            item.fast_job_id
            for item in second
        }

        child_jobs = (
            database.query(
                AnalysisJobRecord
            )
            .filter(
                AnalysisJobRecord.parent_job_id
                == email_job.id
            )
            .filter(
                AnalysisJobRecord.analysis_type
                == "file"
            )
            .filter(
                AnalysisJobRecord.mode
                == "automatic"
            )
            .all()
        )

        assert len(
            child_jobs
        ) == 2