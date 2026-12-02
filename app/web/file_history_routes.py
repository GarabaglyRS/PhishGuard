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
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.services.file_analysis_history_query_service import (
    get_file_analysis_by_id,
    list_file_analyses,
)


router = APIRouter(
    tags=["История анализа файлов"],
)


templates = Jinja2Templates(
    directory="app/templates"
)


def parse_boolean_filter(
    value: str | None,
) -> bool | None:

    if value == "yes":
        return True

    if value == "no":
        return False

    return None


@router.get(
    "/history/files",
    response_class=HTMLResponse,
)
def file_history_page(
    request: Request,

    page: int = Query(
        default=1,
        ge=1,
    ),

    risk_level: str = "",

    has_urls: str = "",

    analysis_limited: str = "",

    database: Session = Depends(
        get_db
    ),
) -> HTMLResponse:

    risk_level = (
        risk_level
        if risk_level in {
            "low",
            "medium",
            "high",
        }
        else ""
    )

    history = list_file_analyses(
        database=database,
        page=page,
        page_size=20,

        risk_level=(
            risk_level
            or None
        ),

        has_urls=(
            parse_boolean_filter(
                has_urls
            )
        ),

        analysis_limited=(
            parse_boolean_filter(
                analysis_limited
            )
        ),
    )

    query_parameters = {}

    if risk_level:
        query_parameters[
            "risk_level"
        ] = risk_level

    if has_urls:
        query_parameters[
            "has_urls"
        ] = has_urls

    if analysis_limited:
        query_parameters[
            "analysis_limited"
        ] = analysis_limited

    def page_url(
        target_page: int,
    ) -> str:
        parameters = {
            **query_parameters,
            "page": target_page,
        }

        return (
            "/history/files?"
            + urlencode(parameters)
        )

    return templates.TemplateResponse(
        request=request,
        name="file_history.html",

        context={
            "request": request,

            "page_title": (
                "Журнал проверок"
            ),

            "active_page": "history",

            "history": history,

            "selected_risk_level": (
                risk_level
            ),

            "selected_has_urls": (
                has_urls
            ),

            "selected_analysis_limited": (
                analysis_limited
            ),

            "previous_page_url": (
                page_url(
                    history.page - 1
                )
                if history.page > 1
                else None
            ),

            "next_page_url": (
                page_url(
                    history.page + 1
                )
                if history.page
                < history.total_pages
                else None
            ),
        },
    )


@router.get(
    "/file-analyses/{analysis_id}",
    response_class=HTMLResponse,
)
def file_analysis_detail_page(
    request: Request,

    analysis_id: str,

    database: Session = Depends(
        get_db
    ),
) -> HTMLResponse:

    analysis = get_file_analysis_by_id(
        database=database,
        analysis_id=analysis_id,
    )

    if analysis is None:
        raise HTTPException(
            status_code=(
                status.HTTP_404_NOT_FOUND
            ),
            detail=(
                "Анализ файла не найден."
            ),
        )

    return templates.TemplateResponse(
        request=request,

        name="file_analysis_detail.html",

        context={
            "request": request,

            "page_title": (
                "Отчёт анализа файла"
            ),

            "active_page": "history",

            "analysis": analysis,
        },
    )