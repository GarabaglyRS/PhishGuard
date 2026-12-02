from __future__ import annotations

from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.services.analysis_job_service import (
    create_analysis_job,
    get_latest_owned_analysis_job,
    list_owned_analysis_jobs,
    mark_job_completed,
)


OWNER = (
    "11111111-1111-1111-1111-111111111111"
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


def create_completed_job(
    *,
    database: Session,
    analysis_type: str,
    score: int,
):
    job = create_analysis_job(
        database=database,
        owner_session_id=OWNER,
        analysis_type=(
            analysis_type
        ),
        mode="standard",
    )

    mark_job_completed(
        database=database,
        job_id=job.id,
        result_record_id=(
            "22222222-2222-2222-2222-222222222222"
        ),
        result_score=score,
        result_risk_level="low",
    )

    return job


def test_all_analysis_types_can_exist_in_my_checks():
    engine = build_engine()

    with Session(
        bind=engine
    ) as database:

        for analysis_type in (
            "url",
            "text",
            "email",
            "file",
        ):
            create_completed_job(
                database=database,
                analysis_type=(
                    analysis_type
                ),
                score=10,
            )

        jobs = (
            list_owned_analysis_jobs(
                database=database,
                owner_session_id=OWNER,
            )
        )

        types = {
            job.analysis_type
            for job in jobs
        }

        assert types == {
            "url",
            "text",
            "email",
            "file",
        }


def test_latest_job_is_returned_per_analysis_type():
    engine = build_engine()

    with Session(
        bind=engine
    ) as database:

        create_completed_job(
            database=database,
            analysis_type="url",
            score=10,
        )

        create_completed_job(
            database=database,
            analysis_type="text",
            score=20,
        )

        latest_url = (
            get_latest_owned_analysis_job(
                database=database,
                owner_session_id=OWNER,
                analysis_type="url",
            )
        )

        latest_text = (
            get_latest_owned_analysis_job(
                database=database,
                owner_session_id=OWNER,
                analysis_type="text",
            )
        )

        assert (
            latest_url
            is not None
        )

        assert (
            latest_text
            is not None
        )

        assert (
            latest_url.analysis_type
            == "url"
        )

        assert (
            latest_text.analysis_type
            == "text"
        )