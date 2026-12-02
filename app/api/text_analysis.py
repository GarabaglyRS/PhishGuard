# from fastapi import (
#     APIRouter,
#     HTTPException,
#     status,
# )

# from app.analyzers.text.analyzer import (
#     TextAnalysisError,
#     analyze_text,
# )
# from app.analyzers.text.schemas import (
#     TextAnalysisRequest,
#     TextAnalysisResult,
# )


# router = APIRouter(
#     prefix="/api/v1/text",
#     tags=["Анализ текста"],
# )


# @router.post(
#     "/analyze",
#     response_model=TextAnalysisResult,
#     summary="Проверить текст сообщения",
# )
# def analyze_text_endpoint(
#     request: TextAnalysisRequest,
# ) -> TextAnalysisResult:
#     """
#     Анализирует сообщение на признаки
#     фишинга и социальной инженерии.
#     """

#     try:
#         return analyze_text(
#             request.text
#         )

#     except TextAnalysisError as error:
#         raise HTTPException(
#             status_code=(
#                 status
#                 .HTTP_422_UNPROCESSABLE_ENTITY
#             ),
#             detail=str(error),
#         ) from error

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    status,
)
from sqlalchemy.orm import Session

from app.analyzers.text.analyzer import (
    TextAnalysisError,
)
from app.analyzers.text.schemas import (
    TextAnalysisRequest,
    TextAnalysisResult,
)
from app.db.session import get_db
from app.services.text_analysis_service import (
    analyze_and_store_text,
)


router = APIRouter(
    prefix="/api/v1/text",
    tags=["Анализ текста"],
)


@router.post(
    "/analyze",
    response_model=TextAnalysisResult,
    summary="Проверить текст сообщения",
)
def analyze_text_endpoint(
    request: TextAnalysisRequest,
    database: Session = Depends(
        get_db
    ),
) -> TextAnalysisResult:
    try:
        return analyze_and_store_text(
            raw_text=request.text,
            database=database,
        )

    except TextAnalysisError as error:
        raise HTTPException(
            status_code=(
                status
                .HTTP_422_UNPROCESSABLE_ENTITY
            ),
            detail=str(error),
        ) from error