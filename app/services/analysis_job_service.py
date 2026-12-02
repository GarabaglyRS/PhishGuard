from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models.analysis import (
    AnalysisJobRecord,
)
from app.db.models.analysis import (
    utc_now,
)


VALID_JOB_STATUSES = {
    "queued",
    "running",
    "completed",
    "failed",
}


def create_analysis_job(
    *,
    database: Session,
    owner_session_id: str,
    analysis_type: str,
    mode: str = "fast",
    parent_job_id: str | None = None,
) -> AnalysisJobRecord:

    job = AnalysisJobRecord(
        owner_session_id=(
            owner_session_id
        ),

        analysis_type=(
            analysis_type
        ),

        mode=mode,

        status="queued",

        progress=0,

        current_stage=(
            "Задание создано"
        ),

        parent_job_id=(
            parent_job_id
        ),
    )

    database.add(
        job
    )

    database.commit()

    database.refresh(
        job
    )

    return job


def get_analysis_job(
    *,
    database: Session,
    job_id: str,
) -> AnalysisJobRecord | None:

    return database.get(
        AnalysisJobRecord,
        job_id,
    )


def get_owned_analysis_job(
    *,
    database: Session,
    job_id: str,
    owner_session_id: str,
) -> AnalysisJobRecord | None:

    statement = (
        select(
            AnalysisJobRecord
        )
        .where(
            AnalysisJobRecord.id
            == job_id,

            AnalysisJobRecord
            .owner_session_id
            == owner_session_id,
        )
    )

    return (
        database.execute(
            statement
        )
        .scalars()
        .first()
    )


def list_owned_analysis_jobs(
    *,
    database: Session,
    owner_session_id: str,
    limit: int = 100,
) -> list[
    AnalysisJobRecord
]:

    statement = (
        select(
            AnalysisJobRecord
        )
        .where(
            AnalysisJobRecord
            .owner_session_id
            == owner_session_id
        )
        .order_by(
            AnalysisJobRecord
            .created_at
            .desc()
        )
        .limit(
            max(
                1,
                min(
                    limit,
                    100,
                ),
            )
        )
    )

    return list(
        database.execute(
            statement
        )
        .scalars()
        .all()
    )


def mark_job_running(
    *,
    database: Session,
    job_id: str,
    progress: int,
    stage: str,
) -> None:

    job = get_analysis_job(
        database=database,
        job_id=job_id,
    )

    if job is None:
        return

    job.status = "running"

    job.progress = max(
        0,
        min(
            progress,
            99,
        ),
    )

    job.current_stage = stage

    database.commit()


def mark_job_completed(
    *,
    database: Session,
    job_id: str,
    result_record_id: str,
    result_score: int,
    result_risk_level: str,
) -> None:

    job = get_analysis_job(
        database=database,
        job_id=job_id,
    )

    if job is None:
        return

    job.status = "completed"

    job.progress = 100

    job.current_stage = (
        "Анализ завершён"
    )

    job.result_record_id = (
        result_record_id
    )

    job.result_score = (
        result_score
    )

    job.result_risk_level = (
        result_risk_level
    )

    job.completed_at = utc_now()

    database.commit()


def mark_job_failed(
    *,
    database: Session,
    job_id: str,
    public_message: str,
) -> None:

    job = get_analysis_job(
        database=database,
        job_id=job_id,
    )

    if job is None:
        return

    job.status = "failed"

    job.progress = 100

    job.current_stage = (
        "Анализ завершился ошибкой"
    )

    job.error_message = (
        public_message[:500]
    )

    job.completed_at = utc_now()

    database.commit()

def get_latest_owned_analysis_job(
    *,
    database: Session,
    owner_session_id: str,
    analysis_type: str,
) -> AnalysisJobRecord | None:
    """
    Возвращает последнее задание
    определённого типа для пользователя.

    Используется для восстановления
    состояния страницы анализатора
    после переходов между разделами.
    """

    statement = (
        select(
            AnalysisJobRecord
        )
        .where(
            AnalysisJobRecord
            .owner_session_id
            == owner_session_id,

            AnalysisJobRecord
            .analysis_type
            == analysis_type,
        )
        .order_by(
            AnalysisJobRecord
            .created_at
            .desc()
        )
        .limit(1)
    )

    return (
        database.execute(
            statement
        )
        .scalars()
        .first()
    )