from __future__ import annotations

from fastapi import Request
from sqlalchemy.orm import Session

from app.services.analysis_job_service import (
    create_analysis_job,
    mark_job_completed,
    mark_job_failed,
    mark_job_running,
)
from app.services.user_session_service import (
    resolve_user_session_id,
)


def start_user_analysis(
    *,
    request: Request,
    database: Session,
    analysis_type: str,
    mode: str = "standard",
):
    """
    Создаёт job до запуска анализатора.

    Поэтому задание существует даже
    тогда, когда пользователь покинул
    страницу анализа.
    """

    (
        owner_session_id,
        _should_set_cookie,
    ) = resolve_user_session_id(
        request
    )

    job = create_analysis_job(
        database=database,

        owner_session_id=(
            owner_session_id
        ),

        analysis_type=(
            analysis_type
        ),

        mode=mode,
    )

    mark_job_running(
        database=database,

        job_id=job.id,

        progress=10,

        stage=(
            "Выполняется анализ"
        ),
    )

    return job


def get_result_record_id(
    result,
) -> str:

    value = getattr(
        result,
        "analysis_id",
        None,
    )

    if value is None:
        value = getattr(
            result,
            "id",
            None,
        )

    if not value:
        raise RuntimeError(
            "Результат анализа не содержит "
            "идентификатор сохранённой записи."
        )

    return str(
        value
    )


def get_result_score(
    result,
) -> int:

    for attribute in (
        "score",
        "final_score",
        "risk_score",
    ):
        value = getattr(
            result,
            attribute,
            None,
        )

        if value is not None:
            return int(
                round(
                    value
                )
            )

    raise RuntimeError(
        "Результат анализа "
        "не содержит итоговую оценку."
    )


def get_result_risk_level(
    result,
) -> str:

    value = getattr(
        result,
        "risk_level",
        None,
    )

    if value is None:
        raise RuntimeError(
            "Результат анализа "
            "не содержит risk_level."
        )

    enum_value = getattr(
        value,
        "value",
        None,
    )

    if enum_value is not None:
        return str(
            enum_value
        )

    return str(
        value
    ).lower()


def complete_user_analysis(
    *,
    database: Session,
    job_id: str,
    result,
) -> None:

    mark_job_completed(
        database=database,

        job_id=job_id,

        result_record_id=(
            get_result_record_id(
                result
            )
        ),

        result_score=(
            get_result_score(
                result
            )
        ),

        result_risk_level=(
            get_result_risk_level(
                result
            )
        ),
    )


def fail_user_analysis(
    *,
    database: Session,
    job_id: str,
    message: str,
) -> None:

    mark_job_failed(
        database=database,

        job_id=job_id,

        public_message=message,
    )