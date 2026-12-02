from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.db.base import Base

from app.services.analysis_job_service import (
    create_analysis_job,
    get_owned_analysis_job,
    mark_job_completed,
)


def build_engine():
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


def test_job_is_owned_by_session() -> None:
    engine = build_engine()

    with Session(
        bind=engine
    ) as database:

        job = create_analysis_job(
            database=database,

            owner_session_id=(
                "11111111-1111-1111-1111-111111111111"
            ),

            analysis_type="file",
        )

        owned = get_owned_analysis_job(
            database=database,

            job_id=job.id,

            owner_session_id=(
                "11111111-1111-1111-1111-111111111111"
            ),
        )

        assert owned is not None


def test_other_session_cannot_read_job() -> None:
    engine = build_engine()

    with Session(
        bind=engine
    ) as database:

        job = create_analysis_job(
            database=database,

            owner_session_id=(
                "11111111-1111-1111-1111-111111111111"
            ),

            analysis_type="file",
        )

        result = get_owned_analysis_job(
            database=database,

            job_id=job.id,

            owner_session_id=(
                "22222222-2222-2222-2222-222222222222"
            ),
        )

        assert result is None


def test_completed_job_keeps_result_reference() -> None:
    engine = build_engine()

    with Session(
        bind=engine
    ) as database:

        job = create_analysis_job(
            database=database,

            owner_session_id=(
                "11111111-1111-1111-1111-111111111111"
            ),

            analysis_type="file",
        )

        mark_job_completed(
            database=database,

            job_id=job.id,

            result_record_id=(
                "33333333-3333-3333-3333-333333333333"
            ),

            result_score=42,

            result_risk_level="medium",
        )

        database.refresh(
            job
        )

        assert (
            job.status
            == "completed"
        )

        assert (
            job.progress
            == 100
        )

        assert (
            job.result_score
            == 42
        )