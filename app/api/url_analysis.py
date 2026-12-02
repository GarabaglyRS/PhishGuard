# from fastapi import (
#     APIRouter,
#     HTTPException,
#     status,
# )

# from app.analyzers.url.analyzer import (
#     analyze_url,
# )
# from app.analyzers.url.normalizer import (
#     UrlNormalizationError,
# )
# from app.analyzers.url.schemas import (
#     UrlAnalysisRequest,
#     UrlAnalysisResult,
# )


# router = APIRouter(
#     prefix="/api/v1/url",
#     tags=["Анализ URL"],
# )


# @router.post(
#     "/analyze",
#     response_model=UrlAnalysisResult,
#     summary="Проверить URL-адрес",
# )
# async def analyze_url_endpoint(
#     request: UrlAnalysisRequest,
# ) -> UrlAnalysisResult:
#     """
#     API-метод анализа URL.

#     Этот же endpoint позднее будет использовать
#     Mattermost-бот.
#     """

#     try:
#         return analyze_url(request.url)

#     except UrlNormalizationError as error:
#         raise HTTPException(
#             status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
#             detail=str(error),
#         ) from error

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    status,
)
from sqlalchemy.orm import Session

from app.analyzers.url.normalizer import (
    UrlNormalizationError,
)
from app.analyzers.url.schemas import (
    UrlAnalysisRequest,
    UrlAnalysisResult,
)
from app.db.session import get_db
from app.services.url_analysis_service import (
    analyze_and_store_url,
)


router = APIRouter(
    prefix="/api/v1/url",
    tags=["Анализ URL"],
)


@router.post(
    "/analyze",
    response_model=UrlAnalysisResult,
    summary="Проверить URL-адрес",
)
async def analyze_url_endpoint(
    request: UrlAnalysisRequest,
    database: Session = Depends(
        get_db
    ),
) -> UrlAnalysisResult:
    """
    Выполняет URL-анализ
    и сохраняет его в истории.
    """

    try:
        return analyze_and_store_url(
            raw_url=request.url,
            database=database,
        )

    except UrlNormalizationError as error:
        raise HTTPException(
            status_code=(
                status
                .HTTP_422_UNPROCESSABLE_ENTITY
            ),
            detail=str(error),
        ) from error