from __future__ import annotations

from urllib.parse import urlencode

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    Request,
    status,
)
from fastapi.responses import HTMLResponse
from fastapi.templating import (
    Jinja2Templates,
)
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.services.text_analysis_history_query_service import (
    get_text_analysis_by_id,
    list_text_analyses,
)


router = APIRouter(
    tags=["История текстовых анализов"],
)


templates = Jinja2Templates(
    directory="app/templates"
)


def build_text_history_url(
    *,
    page: int,
    risk_level: str | None,
    has_urls: str | None,
) -> str:
    """
    Формирует адрес страницы истории,
    сохраняя выбранные фильтры.
    """

    parameters: dict[
        str,
        str | int,
    ] = {
        "page": page,
    }

    prepared_risk_level = str(
        risk_level or ""
    ).strip()

    prepared_has_urls = str(
        has_urls or ""
    ).strip()

    if prepared_risk_level:
        parameters[
            "risk_level"
        ] = prepared_risk_level

    if prepared_has_urls:
        parameters[
            "has_urls"
        ] = prepared_has_urls

    return (
        "/history/text?"
        + urlencode(
            parameters
        )
    )


@router.get(
    "/history/text",
    response_class=HTMLResponse,
    summary="История текстовых анализов",
)
def text_history_page(
    request: Request,

    page: int = Query(
        default=1,
        ge=1,
    ),

    risk_level: str | None = Query(
        default=None,
        max_length=20,
    ),

    has_urls: str | None = Query(
        default=None,
        max_length=10,
    ),

    database: Session = Depends(
        get_db
    ),
) -> HTMLResponse:
    """
    Показывает историю текстовых проверок.
    """

    prepared_risk_level = str(
        risk_level or ""
    ).strip().lower()

    if prepared_risk_level not in {
        "low",
        "medium",
        "high",
    }:
        prepared_risk_level = ""

    prepared_has_urls = str(
        has_urls or ""
    ).strip().lower()

    normalized_has_urls = None

    if prepared_has_urls == "yes":
        normalized_has_urls = True

    elif prepared_has_urls == "no":
        normalized_has_urls = False

    else:
        prepared_has_urls = ""

    history = list_text_analyses(
        database=database,
        page=page,
        page_size=20,

        risk_level=(
            prepared_risk_level
            or None
        ),

        has_urls=(
            normalized_has_urls
        ),
    )

    previous_page_url = None
    next_page_url = None

    if history.page > 1:
        previous_page_url = (
            build_text_history_url(
                page=history.page - 1,
                risk_level=(
                    prepared_risk_level
                ),
                has_urls=(
                    prepared_has_urls
                ),
            )
        )

    if (
        history.page
        < history.total_pages
    ):
        next_page_url = (
            build_text_history_url(
                page=history.page + 1,
                risk_level=(
                    prepared_risk_level
                ),
                has_urls=(
                    prepared_has_urls
                ),
            )
        )

    return templates.TemplateResponse(
        request=request,
        name="text_history.html",
        context={
            "request": request,

            "page_title": (
                "История анализов"
            ),

            "active_page": "history",

            "history": history,

            "selected_risk_level": (
                prepared_risk_level
            ),

            "selected_has_urls": (
                prepared_has_urls
            ),

            "previous_page_url": (
                previous_page_url
            ),

            "next_page_url": (
                next_page_url
            ),
        },
    )


@router.get(
    "/text-analyses/{analysis_id}",
    response_class=HTMLResponse,
    summary="Подробный текстовый отчёт",
)
def text_analysis_detail_page(
    request: Request,

    analysis_id: str,

    database: Session = Depends(
        get_db
    ),
) -> HTMLResponse:
    """
    Показывает сохранённый
    текстовый анализ по UUID.
    """

    analysis = (
        get_text_analysis_by_id(
            database=database,
            analysis_id=analysis_id,
        )
    )

    if analysis is None:
        raise HTTPException(
            status_code=(
                status.HTTP_404_NOT_FOUND
            ),
            detail=(
                "Текстовый анализ "
                "с указанным ID не найден."
            ),
        )

    return templates.TemplateResponse(
        request=request,
        name="text_analysis_detail.html",
        context={
            "request": request,

            "page_title": (
                "Отчёт анализа текста"
            ),

            "active_page": "history",

            "analysis": analysis,
        },
    )