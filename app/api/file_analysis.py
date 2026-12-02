from __future__ import annotations

from typing import Annotated

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    UploadFile,
    status,
)
from sqlalchemy.orm import Session
from starlette.concurrency import (
    run_in_threadpool,
)

from app.analyzers.file.inspector import (
    FileInspectionError,
)
from app.analyzers.file.ooxml_parser import (
    OoxmlParsingError,
)
from app.analyzers.file.ooxml_schemas import (
    OoxmlAnalysisResult,
)
from app.analyzers.file.pdf_parser import (
    PdfParsingError,
)
from app.analyzers.file.pdf_schemas import (
    PdfAnalysisResult,
)
from app.db.session import get_db
from app.services.file_analysis_service import (
    analyze_and_store_file,
    analyze_and_store_pdf,
)
from app.services.file_upload_service import (
    FileUploadError,
    read_pdf_upload,
    read_supported_document_upload,
)


router = APIRouter(
    prefix="/api/v1/files",

    tags=[
        "Анализ файлов"
    ],
)


@router.post(
    "/analyze",

    response_model=(
        PdfAnalysisResult
        | OoxmlAnalysisResult
    ),

    summary=(
        "Проверить PDF, DOCX или XLSX"
    ),
)
async def analyze_file_endpoint(
    file: Annotated[
        UploadFile,

        File(
            description=(
                "PDF, DOCX или XLSX "
                "для анализа"
            )
        ),
    ],

    database: Session = Depends(
        get_db
    ),
):

    try:

        (
            filename,
            raw_file,
        ) = (
            await
            read_supported_document_upload(
                file
            )
        )

        return await run_in_threadpool(
            analyze_and_store_file,

            raw_file=(
                raw_file
            ),

            filename=(
                filename
            ),

            database=(
                database
            ),
        )

    except (
        FileUploadError,
        FileInspectionError,
        PdfParsingError,
        OoxmlParsingError,
        ValueError,
    ) as error:

        raise HTTPException(
            status_code=(
                status
                .HTTP_422_UNPROCESSABLE_ENTITY
            ),

            detail=str(
                error
            ),
        ) from error


@router.post(
    "/pdf/analyze",

    response_model=(
        PdfAnalysisResult
    ),

    summary=(
        "Проверить PDF"
    ),
)
async def analyze_pdf_endpoint(
    file: Annotated[
        UploadFile,

        File(
            description=(
                "PDF-документ "
                "для анализа"
            )
        ),
    ],

    database: Session = Depends(
        get_db
    ),
) -> PdfAnalysisResult:

    try:

        (
            filename,
            raw_pdf,
        ) = (
            await
            read_pdf_upload(
                file
            )
        )

        return await run_in_threadpool(
            analyze_and_store_pdf,

            raw_pdf=(
                raw_pdf
            ),

            filename=(
                filename
            ),

            database=(
                database
            ),
        )

    except (
        FileUploadError,
        FileInspectionError,
        PdfParsingError,
        ValueError,
    ) as error:

        raise HTTPException(
            status_code=(
                status
                .HTTP_422_UNPROCESSABLE_ENTITY
            ),

            detail=str(
                error
            ),
        ) from error
