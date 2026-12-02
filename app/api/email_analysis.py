from __future__ import annotations

from typing import Annotated

from fastapi import (
    APIRouter,
    File,
    HTTPException,
    UploadFile,
    status,
)

from app.analyzers.email.eml_parser import (
    EmlParsingError,
)
from app.analyzers.email.schemas import (
    EmailAnalysisResult,
)
from app.services.email_upload_service import (
    EmailUploadError,
    read_eml_upload,
)

from fastapi import Depends

from sqlalchemy.orm import Session

from app.db.session import (
    get_db,
)

from app.services.email_analysis_service import (
    analyze_and_store_email,
)

from starlette.concurrency import (
    run_in_threadpool,
)

router = APIRouter(
    prefix="/api/v1/email",
    tags=["Анализ электронной почты"],
)


@router.post(
    "/analyze",
    response_model=EmailAnalysisResult,
    summary="Проверить EML-письмо",
)
async def analyze_email_endpoint(
    file: Annotated[
        UploadFile,
        File(
            description=(
                "Письмо в формате .eml"
            )
        ),
    ],

    database: Session = Depends(
        get_db
    ),
) -> EmailAnalysisResult:
    """
    Загружает, анализирует
    и сохраняет один EML-файл.
    """

    try:
        (
            _filename,
            raw_eml,
        ) = await read_eml_upload(
            file
        )

        return await run_in_threadpool(
            analyze_and_store_email,
            raw_eml=raw_eml,
            database=database,
)

    except (
        EmailUploadError,
        EmlParsingError,
    ) as error:
        raise HTTPException(
            status_code=(
                status
                .HTTP_422_UNPROCESSABLE_ENTITY
            ),
            detail=str(error),
        ) from error