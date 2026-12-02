# from typing import Literal

# from fastapi import (
#     APIRouter,
#     Depends,
#     HTTPException,
#     Query,
#     Request,
#     status,
# )
# from fastapi.responses import HTMLResponse
# from fastapi.templating import (
#     Jinja2Templates,
# )
# from sqlalchemy.orm import Session

# from app.db.session import get_db
# from app.services.analysis_history_query_service import (
#     get_url_analysis_by_id,
#     list_url_analyses,
# )


# router = APIRouter(
#     tags=["Веб-интерфейс истории"],
# )


# templates = Jinja2Templates(
#     directory="app/templates"
# )


# @router.get(
#     "/history",
#     response_class=HTMLResponse,
#     summary="Страница истории анализов",
# )
# def history_page(
#     request: Request,
#     page: int = Query(
#         default=1,
#         ge=1,
#     ),
#     risk_level: Literal[
#         "low",
#         "medium",
#         "high",
#     ] | None = Query(
#         default=None
#     ),
#     domain: str | None = Query(
#         default=None,
#         max_length=253,
#     ),
#     database: Session = Depends(
#         get_db
#     ),
# ) -> HTMLResponse:
#     """
#     Показывает список выполненных URL-анализов.
#     """

#     history = list_url_analyses(
#         database=database,
#         page=page,
#         page_size=20,
#         risk_level=risk_level,
#         domain_query=domain,
#     )

#     return templates.TemplateResponse(
#         request=request,
#         name="history.html",
#         context={
#             "request": request,
#             "page_title": (
#                 "История URL-анализов"
#             ),
#             "active_page": "history",
#             "history": history,
#             "selected_risk_level": (
#                 risk_level
#             ),
#             "domain_query": (
#                 domain or ""
#             ),
#         },
#     )


# @router.get(
#     "/analyses/{analysis_id}",
#     response_class=HTMLResponse,
#     summary="Подробный сохранённый отчёт",
# )
# def analysis_detail_page(
#     request: Request,
#     analysis_id: str,
#     database: Session = Depends(
#         get_db
#     ),
# ) -> HTMLResponse:
#     """
#     Показывает подробности сохранённого анализа.
#     """

#     analysis = get_url_analysis_by_id(
#         database=database,
#         analysis_id=analysis_id,
#     )

#     if analysis is None:
#         raise HTTPException(
#             status_code=(
#                 status.HTTP_404_NOT_FOUND
#             ),
#             detail=(
#                 "Анализ с указанным ID "
#                 "не найден."
#             ),
#         )

#     return templates.TemplateResponse(
#         request=request,
#         name="analysis_detail.html",
#         context={
#             "request": request,
#             "page_title": (
#                 "Подробный отчёт"
#             ),
#             "active_page": "history",
#             "analysis": analysis,
#         },
#     )


from __future__ import annotations

from pathlib import Path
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
from app.services.analysis_history_query_service import (
    get_url_analysis_by_id,
    list_url_analyses,
    normalize_history_risk_level,
)


APP_DIR = Path(__file__).resolve().parents[1]


router = APIRouter(
    tags=["Веб-интерфейс истории"],
)


templates = Jinja2Templates(
    directory=str(
        APP_DIR / "templates"
    )
)


def build_history_page_url(
    *,
    page: int,
    risk_level: str | None,
    domain: str | None,
) -> str:
    """
    Формирует URL для переключения
    между страницами истории.

    Пустые параметры в адрес не добавляются.
    """

    parameters: dict[
        str,
        str | int,
    ] = {
        "page": max(
            1,
            int(page),
        ),
    }

    prepared_risk_level = (
        normalize_history_risk_level(
            risk_level
        )
    )

    if prepared_risk_level is not None:
        parameters["risk_level"] = (
            prepared_risk_level
        )

    prepared_domain = str(
        domain or ""
    ).strip()

    if prepared_domain:
        parameters["domain"] = (
            prepared_domain
        )

    return (
        "/history?"
        + urlencode(parameters)
    )


@router.get(
    "/history",
    response_class=HTMLResponse,
    summary="Страница истории анализов",
)
def history_page(
    request: Request,

    page: int = Query(
        default=1,
        ge=1,
    ),

    # Пустая строка соответствует
    # варианту «Все уровни».
    risk_level: str | None = Query(
        default=None,
        max_length=20,
    ),

    # Поле принимает как домен,
    # так и полный URL.
    domain: str | None = Query(
        default=None,
        max_length=2048,
    ),

    database: Session = Depends(
        get_db
    ),
) -> HTMLResponse:
    """
    Показывает административную
    историю URL-анализов.
    """

    selected_risk_level = (
        normalize_history_risk_level(
            risk_level
        )
    )

    domain_query = str(
        domain or ""
    ).strip()

    history = list_url_analyses(
        database=database,
        page=page,
        page_size=20,
        risk_level=(
            selected_risk_level
        ),
        domain_query=domain_query,
    )

    previous_page_url: str | None = None
    next_page_url: str | None = None

    if history.page > 1:
        previous_page_url = (
            build_history_page_url(
                page=history.page - 1,
                risk_level=(
                    selected_risk_level
                ),
                domain=domain_query,
            )
        )

    if history.page < history.total_pages:
        next_page_url = (
            build_history_page_url(
                page=history.page + 1,
                risk_level=(
                    selected_risk_level
                ),
                domain=domain_query,
            )
        )

    return templates.TemplateResponse(
        request=request,
        name="history.html",
        context={
            "request": request,

            "page_title": (
                "Журнал проверок"
            ),

            "active_page": "history",

            "history": history,

            "selected_risk_level": (
                selected_risk_level
            ),

            "domain_query": (
                domain_query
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
    "/analyses/{analysis_id}",
    response_class=HTMLResponse,
    summary="Подробный сохранённый отчёт",
)
def analysis_detail_page(
    request: Request,
    analysis_id: str,
    database: Session = Depends(
        get_db
    ),
) -> HTMLResponse:
    """
    Показывает подробный сохранённый
    отчёт по идентификатору анализа.
    """

    prepared_analysis_id = str(
        analysis_id
    ).strip()

    analysis = get_url_analysis_by_id(
        database=database,
        analysis_id=(
            prepared_analysis_id
        ),
    )

    if analysis is None:
        raise HTTPException(
            status_code=(
                status.HTTP_404_NOT_FOUND
            ),
            detail=(
                "Анализ с указанным ID "
                "не найден."
            ),
        )

    return templates.TemplateResponse(
        request=request,
        name="analysis_detail.html",
        context={
            "request": request,

            "page_title": (
                "Подробный отчёт"
            ),

            "active_page": "history",

            "analysis": analysis,
        },
    )