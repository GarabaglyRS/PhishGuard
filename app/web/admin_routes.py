from __future__ import annotations

from fastapi import (
    APIRouter,
    Request,
)
from fastapi.responses import (
    HTMLResponse,
)
from fastapi.templating import (
    Jinja2Templates,
)


router = APIRouter(
    tags=["Административный интерфейс"],
)


templates = Jinja2Templates(
    directory="app/templates"
)


@router.get(
    "/admin",
    response_class=HTMLResponse,
    summary="Административный раздел",
)
def admin_dashboard(
    request: Request,
) -> HTMLResponse:

    return templates.TemplateResponse(
        request=request,

        name="admin_dashboard.html",

        context={
            "request": request,

            "page_title": (
                "Административный раздел"
            ),

            "active_page": (
                "admin"
            ),
        },
    )