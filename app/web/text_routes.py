from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import (
    APIRouter,
    Depends,
    Form,
    Request,
)
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.analyzers.text.analyzer import (
    TextAnalysisError,
)
from app.db.session import get_db
from app.services.text_analysis_service import (
    analyze_and_store_text,
)
from app.services.user_analysis_tracking_service import (
    complete_user_analysis,
    fail_user_analysis,
    start_user_analysis,
)


APP_DIR = (
    Path(__file__)
    .resolve()
    .parents[1]
)


templates = Jinja2Templates(
    directory=str(
        APP_DIR
        / "templates"
    )
)


router = APIRouter(
    tags=["Веб-интерфейс текста"],
)


def build_text_page_context(
    *,
    submitted_text: str | None = None,
    result: dict[str, Any] | None = None,
    error: str | None = None,
) -> dict[str, Any]:
    """
    Формирует данные страницы
    Text Analyzer.
    """

    return {
        "page_title": (
            "Анализ текстового сообщения"
        ),
        "active_page": "text",
        "submitted_text": submitted_text,
        "result": result,
        "error": error,
    }


@router.get(
    "/text-analysis",
    response_class=HTMLResponse,
    summary="Страница анализа текста",
)
def text_analysis_page(
    request: Request,
) -> HTMLResponse:
    """
    Показывает форму текстового анализа.
    """

    return templates.TemplateResponse(
        request=request,
        name="text_analysis.html",
        context=(
            build_text_page_context()
        ),
    )


@router.post(
    "/analyze-text",
    response_class=HTMLResponse,
    summary="Проверить текст через веб-форму",
)
def analyze_text_form(
    request: Request,

    text: str = Form(...),

    database: Session = Depends(
        get_db
    ),
) -> HTMLResponse:
    """
    Выполняет существующий Text Analyzer
    и одновременно регистрирует проверку
    в пользовательской истории.
    """

    submitted_text = (
        text.strip()
    )

    job = start_user_analysis(
        request=request,
        database=database,
        analysis_type="text",
        mode="standard",
    )

    try:
        analysis_result = (
            analyze_and_store_text(
                raw_text=submitted_text,
                database=database,
            )
        )

        complete_user_analysis(
            database=database,
            job_id=job.id,
            result=analysis_result,
        )

        return templates.TemplateResponse(
            request=request,
            name="text_analysis.html",
            context=(
                build_text_page_context(
                    submitted_text=(
                        submitted_text
                    ),
                    result=(
                        analysis_result
                        .model_dump(
                            mode="json"
                        )
                    ),
                )
            ),
        )

    except TextAnalysisError as error:
        fail_user_analysis(
            database=database,
            job_id=job.id,
            message=(
                "Не удалось завершить "
                "анализ текста."
            ),
        )

        return templates.TemplateResponse(
            request=request,
            name="text_analysis.html",
            context=(
                build_text_page_context(
                    submitted_text=(
                        submitted_text
                    ),
                    error=str(error),
                )
            ),
            status_code=422,
        )

    except Exception:
        fail_user_analysis(
            database=database,
            job_id=job.id,
            message=(
                "Во время анализа текста "
                "произошла внутренняя ошибка."
            ),
        )

        raise