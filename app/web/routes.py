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

from app.analyzers.url.normalizer import (
    UrlNormalizationError,
)
from app.db.session import get_db
from app.services.url_analysis_service import (
    analyze_and_store_url,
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
    tags=["Веб-интерфейс"],
)


def build_google_safe_browsing_view(
    result: dict[str, Any],
) -> dict[str, Any]:
    """
    Формирует UI-представление Google Safe Browsing
    из общего Threat Intelligence результата.

    Сам анализатор здесь НЕ запускается повторно.
    Используются данные уже выполненного URL Analyzer.
    """

    threat_intelligence = (
        result.get(
            "threat_intelligence"
        )
        or {}
    )

    providers: dict[str, Any] = {}

    for field_name in (
        "provider_statuses",
        "providers",
    ):
        value = (
            threat_intelligence
            .get(
                field_name
            )
        )

        if isinstance(
            value,
            dict,
        ):
            providers = value
            break

    if not providers:
        value = result.get(
            "threat_intelligence_providers"
        )

        if isinstance(
            value,
            dict,
        ):
            providers = value

    gsb_status = providers.get(
        "google_safe_browsing_v5"
    )

    all_matches = (
        threat_intelligence
        .get(
            "matches"
        )
        or []
    )

    gsb_matches: list[
        dict[str, Any]
    ] = []

    for item in all_matches:
        if not isinstance(
            item,
            dict,
        ):
            continue

        if (
            item.get("source")
            == "google_safe_browsing_v5"
        ):
            gsb_matches.append(
                item
            )

    matched = bool(
        gsb_matches
    )

    risk_score: int | None = None

    if matched:
        scores = [
            int(
                item.get(
                    "score",
                    100,
                )
            )
            for item
            in gsb_matches
        ]

        risk_score = max(
            scores,
            default=100,
        )

    if (
        gsb_status is None
        and matched
    ):
        gsb_status = "available"

    if gsb_status == "available":
        if matched:
            message = (
                "URL найден в списках "
                "известных угроз Google."
            )
        else:
            message = (
                "Google Safe Browsing "
                "не обнаружил совпадений. "
                "Это не гарантирует "
                "безопасность URL."
            )

    elif gsb_status == "disabled":
        message = (
            "Google Safe Browsing отключён "
            "в настройках приложения."
        )

    elif gsb_status == "unavailable":
        message = (
            "Google Safe Browsing "
            "временно недоступен."
        )

    else:
        message = (
            "Статус Google Safe Browsing "
            "не был передан в результат анализа."
        )

    return {
        "status": (
            gsb_status
            or "unknown"
        ),
        "matched": matched,
        "risk_score": risk_score,
        "matches": gsb_matches,
        "message": message,
    }


def enrich_url_result_for_template(
    result: dict[str, Any],
) -> dict[str, Any]:
    """
    Добавляет UI-поле Google Safe Browsing.

    Аналитическую логику и risk score
    не изменяет.
    """

    prepared = dict(
        result
    )

    prepared[
        "google_safe_browsing"
    ] = (
        build_google_safe_browsing_view(
            prepared
        )
    )

    return prepared


def build_page_context(
    *,
    submitted_url: str | None = None,
    result: dict[str, Any] | None = None,
    error: str | None = None,
) -> dict[str, Any]:
    """
    Формирует данные главной страницы.
    """

    return {
        "page_title": (
            "Система анализа "
            "фишинговых угроз"
        ),
        "active_page": "url",
        "submitted_url": submitted_url,
        "result": result,
        "error": error,
    }


def render_home_page(
    *,
    request: Request,
    submitted_url: str | None = None,
    result: dict[str, Any] | None = None,
    error: str | None = None,
    status_code: int = 200,
) -> HTMLResponse:
    """
    Отображает URL Analyzer.
    """

    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context=(
            build_page_context(
                submitted_url=(
                    submitted_url
                ),
                result=result,
                error=error,
            )
        ),
        status_code=status_code,
    )


@router.get(
    "/",
    response_class=HTMLResponse,
    summary="Главная страница",
)
async def home_page(
    request: Request,
) -> HTMLResponse:
    """
    Показывает URL Analyzer.
    """

    return render_home_page(
        request=request,
    )


@router.post(
    "/analyze-url",
    response_class=HTMLResponse,
    summary="Проверить URL через веб-форму",
)
async def analyze_url_form(
    request: Request,

    url: str = Form(...),

    database: Session = Depends(
        get_db
    ),
) -> HTMLResponse:
    """
    Анализирует URL, сохраняет результат
    и регистрирует пользовательскую проверку.
    """

    submitted_url = (
        url.strip()
    )

    job = start_user_analysis(
        request=request,
        database=database,
        analysis_type="url",
        mode="standard",
    )

    try:
        analysis_result = (
            analyze_and_store_url(
                raw_url=submitted_url,
                database=database,
            )
        )

        complete_user_analysis(
            database=database,
            job_id=job.id,
            result=analysis_result,
        )

        result = (
            analysis_result
            .model_dump(
                mode="json"
            )
        )

        result = (
            enrich_url_result_for_template(
                result
            )
        )

        return render_home_page(
            request=request,
            submitted_url=(
                submitted_url
            ),
            result=result,
        )

    except UrlNormalizationError as error:
        fail_user_analysis(
            database=database,
            job_id=job.id,
            message=(
                "Не удалось завершить "
                "анализ URL."
            ),
        )

        return render_home_page(
            request=request,
            submitted_url=(
                submitted_url
            ),
            error=str(error),
            status_code=422,
        )

    except Exception:
        fail_user_analysis(
            database=database,
            job_id=job.id,
            message=(
                "Во время анализа URL "
                "произошла внутренняя ошибка."
            ),
        )

        raise