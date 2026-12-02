from __future__ import annotations

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Request,
    status,
)
from sqlalchemy.orm import Session

from app.db.session import get_db

from app.services.analysis_job_service import (
    get_owned_analysis_job,
)

from app.services.user_session_service import (
    get_existing_user_session_id,
)

from app.services.analysis_job_service import (
    get_latest_owned_analysis_job,
)


router = APIRouter(
    prefix="/api/v1/my-checks",

    tags=["Мои проверки"],
)


@router.get(
    "/{job_id}",
)
def get_my_check_status(
    request: Request,

    job_id: str,

    database: Session = Depends(
        get_db
    ),
):
    owner_session_id = (
        get_existing_user_session_id(
            request
        )
    )

    if owner_session_id is None:
        raise HTTPException(
            status_code=(
                status.HTTP_404_NOT_FOUND
            ),

            detail=(
                "Проверка не найдена."
            ),
        )

    job = get_owned_analysis_job(
        database=database,

        job_id=job_id,

        owner_session_id=(
            owner_session_id
        ),
    )

    if job is None:
        raise HTTPException(
            status_code=(
                status.HTTP_404_NOT_FOUND
            ),

            detail=(
                "Проверка не найдена."
            ),
        )

    return {
        "id": job.id,

        "analysis_type": (
            job.analysis_type
        ),

        "mode": (
            job.mode
        ),

        "status": (
            job.status
        ),

        "progress": (
            job.progress
        ),

        "current_stage": (
            job.current_stage
        ),

        "result_score": (
            job.result_score
        ),

        "result_risk_level": (
            job.result_risk_level
        ),

        "error_message": (
            job.error_message
        ),
    }

@router.get(
    "/latest/{analysis_type}",
)
def get_latest_my_check(
    request: Request,

    analysis_type: str,

    database: Session = Depends(
        get_db
    ),
):

    allowed_types = {
        "url",
        "text",
        "email",
        "file",
    }

    if (
        analysis_type
        not in allowed_types
    ):
        raise HTTPException(
            status_code=404,
            detail=(
                "Тип проверки не найден."
            ),
        )


    owner_session_id = (
        get_existing_user_session_id(
            request
        )
    )


    if owner_session_id is None:

        return {
            "exists": False
        }


    job = (
        get_latest_owned_analysis_job(
            database=database,

            owner_session_id=(
                owner_session_id
            ),

            analysis_type=(
                analysis_type
            ),
        )
    )


    if job is None:

        return {
            "exists": False
        }


    return {
        "exists": True,

        "id": job.id,

        "analysis_type": (
            job.analysis_type
        ),

        "mode": (
            job.mode
        ),

        "status": (
            job.status
        ),

        "progress": (
            job.progress
        ),

        "current_stage": (
            job.current_stage
        ),

        "result_score": (
            job.result_score
        ),

        "result_risk_level": (
            job.result_risk_level
        ),

        "detail_url": (
            f"/my-checks/{job.id}"
        ),
    }