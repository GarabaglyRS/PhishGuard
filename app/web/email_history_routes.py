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
from fastapi.responses import (
    HTMLResponse,
)
from fastapi.templating import (
    Jinja2Templates,
)
from sqlalchemy.orm import Session

from app.db.session import (
    get_db,
)
from app.services.email_analysis_history_query_service import (
    get_email_analysis_by_id,
    list_email_analyses,
)


router = APIRouter(
    tags=["История анализа писем"],
)


templates = Jinja2Templates(
    directory="app/templates"
)


def normalize_boolean_filter(
    value: str | None,
) -> bool | None:
    prepared = str(
        value or ""
    ).strip().lower()

    if prepared == "yes":
        return True

    if prepared == "no":
        return False

    return None


def build_email_history_url(
    *,
    page: int,
    risk_level: str,
    has_urls: str,
    has_attachments: str,
) -> str:
    parameters: dict[
        str,
        str | int,
    ] = {
        "page": page
    }

    if risk_level:
        parameters[
            "risk_level"
        ] = risk_level

    if has_urls:
        parameters[
            "has_urls"
        ] = has_urls

    if has_attachments:
        parameters[
            "has_attachments"
        ] = has_attachments

    return (
        "/history/email?"
        + urlencode(
            parameters
        )
    )


@router.get(
    "/history/email",
    response_class=HTMLResponse,
)
def email_history_page(
    request: Request,

    page: int = Query(
        default=1,
        ge=1,
    ),

    risk_level: str | None = None,

    has_urls: str | None = None,

    has_attachments: str | None = None,

    database: Session = Depends(
        get_db
    ),
) -> HTMLResponse:

    prepared_risk = str(
        risk_level or ""
    ).strip().lower()

    if prepared_risk not in {
        "low",
        "medium",
        "high",
    }:
        prepared_risk = ""

    prepared_urls = str(
        has_urls or ""
    ).strip().lower()

    if prepared_urls not in {
        "yes",
        "no",
    }:
        prepared_urls = ""

    prepared_attachments = str(
        has_attachments or ""
    ).strip().lower()

    if prepared_attachments not in {
        "yes",
        "no",
    }:
        prepared_attachments = ""

    history = list_email_analyses(
        database=database,

        page=page,

        page_size=20,

        risk_level=(
            prepared_risk
            or None
        ),

        has_urls=(
            normalize_boolean_filter(
                prepared_urls
            )
        ),

        has_attachments=(
            normalize_boolean_filter(
                prepared_attachments
            )
        ),
    )

    previous_page_url = None
    next_page_url = None

    if history.page > 1:
        previous_page_url = (
            build_email_history_url(
                page=history.page - 1,

                risk_level=prepared_risk,

                has_urls=prepared_urls,

                has_attachments=(
                    prepared_attachments
                ),
            )
        )

    if (
        history.page
        < history.total_pages
    ):
        next_page_url = (
            build_email_history_url(
                page=history.page + 1,

                risk_level=prepared_risk,

                has_urls=prepared_urls,

                has_attachments=(
                    prepared_attachments
                ),
            )
        )

    return templates.TemplateResponse(
        request=request,

        name="email_history.html",

        context={
            "request": request,

            "page_title": (
                "Журнал проверок"
            ),

            "active_page": "history",

            "history": history,

            "selected_risk_level": (
                prepared_risk
            ),

            "selected_has_urls": (
                prepared_urls
            ),

            "selected_has_attachments": (
                prepared_attachments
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
    "/email-analyses/{analysis_id}",
    response_class=HTMLResponse,
)
def email_analysis_detail_page(
    request: Request,

    analysis_id: str,

    database: Session = Depends(
        get_db
    ),
) -> HTMLResponse:

    analysis = get_email_analysis_by_id(
        database=database,
        analysis_id=analysis_id,
    )

    if analysis is None:
        raise HTTPException(
            status_code=(
                status.HTTP_404_NOT_FOUND
            ),
            detail=(
                "Анализ письма не найден."
            ),
        )

    return templates.TemplateResponse(
        request=request,

        name="email_analysis_detail.html",

        context={
            "request": request,

            "page_title": (
                "Отчёт анализа письма"
            ),

            "active_page": "history",

            "analysis": analysis,
        },
    )