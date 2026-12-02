from __future__ import annotations

import math

from urllib.parse import urlsplit

from sqlalchemy import (
    func,
    or_,
    select,
)
from sqlalchemy.orm import Session

from app.db.models.analysis import (
    UrlAnalysisRecord,
)
from app.schemas.analysis_history import (
    UrlAnalysisHistoryDetail,
    UrlAnalysisHistoryItem,
    UrlAnalysisHistoryPage,
)


ALLOWED_RISK_LEVELS = {
    "low",
    "medium",
    "high",
}


def convert_probability_to_percent(
    probability: float | None,
) -> float | None:
    """
    Преобразует вероятность из диапазона 0–1
    в проценты 0–100.
    """

    if probability is None:
        return None

    return round(
        probability * 100,
        2,
    )


def normalize_domain_search_query(
    raw_value: str | None,
) -> str:
    """
    Преобразует пользовательский ввод
    в hostname для поиска по истории.

    Поддерживаются:
    - example.com;
    - sub.example.com;
    - https://example.com/;
    - https://example.com/private/path;
    - example.com:8080/path.
    """

    prepared = str(
        raw_value or ""
    ).strip().lower()

    if not prepared:
        return ""

    parsed_hostname: str | None = None

    try:
        if "://" in prepared:
            parsed = urlsplit(
                prepared
            )
        else:
            parsed = urlsplit(
                f"//{prepared}"
            )

        parsed_hostname = parsed.hostname

    except ValueError:
        parsed_hostname = None

    if parsed_hostname:
        normalized_hostname = (
            parsed_hostname
            .strip()
            .rstrip(".")
            .lower()
        )

        try:
            return (
                normalized_hostname
                .encode("idna")
                .decode("ascii")
                .lower()
            )

        except UnicodeError:
            return normalized_hostname

    # Резервная обработка повреждённого
    # или частично введённого адреса.
    fallback = prepared

    if fallback.startswith(
        "https://"
    ):
        fallback = fallback[
            len("https://"):
        ]

    elif fallback.startswith(
        "http://"
    ):
        fallback = fallback[
            len("http://"):
        ]

    fallback = fallback.split(
        "/",
        maxsplit=1,
    )[0]

    fallback = fallback.split(
        "?",
        maxsplit=1,
    )[0]

    fallback = fallback.split(
        "#",
        maxsplit=1,
    )[0]

    # Удаляем порт у обычного hostname.
    # IPv6 в истории сохраняется отдельно,
    # поэтому здесь достаточно безопасной
    # обработки пользовательского фильтра.
    if (
        fallback.count(":") == 1
        and not fallback.startswith("[")
    ):
        fallback = fallback.split(
            ":",
            maxsplit=1,
        )[0]

    return (
        fallback
        .strip()
        .rstrip(".")
        .lower()
    )


def normalize_history_risk_level(
    raw_value: str | None,
) -> str | None:
    """
    Нормализует фильтр уровня риска.

    Пустое или неизвестное значение означает,
    что фильтр по риску не применяется.
    """

    prepared = str(
        raw_value or ""
    ).strip().lower()

    if prepared not in ALLOWED_RISK_LEVELS:
        return None

    return prepared


def record_to_history_item(
    record: UrlAnalysisRecord,
) -> UrlAnalysisHistoryItem:
    """
    Преобразует ORM-запись
    в краткую строку истории.
    """

    return UrlAnalysisHistoryItem(
        id=record.id,
        created_at=record.created_at,
        safe_url=record.safe_url,
        hostname=record.hostname,
        registered_domain=(
            record.registered_domain
        ),
        heuristic_score=(
            record.heuristic_score
        ),
        ml_probability_percent=(
            convert_probability_to_percent(
                record.ml_probability
            )
        ),
        threat_intelligence_matched=(
            record
            .threat_intelligence_matched
        ),
        final_score=record.final_score,
        risk_level=record.risk_level,
        verdict=record.verdict,
        analyzer_version=(
            record.analyzer_version
        ),
    )


def record_to_history_detail(
    record: UrlAnalysisRecord,
) -> UrlAnalysisHistoryDetail:
    """
    Преобразует ORM-запись
    в подробный сохранённый отчёт.
    """

    return UrlAnalysisHistoryDetail(
        id=record.id,
        created_at=record.created_at,
        safe_url=record.safe_url,
        url_sha256=record.url_sha256,
        hostname=record.hostname,
        registered_domain=(
            record.registered_domain
        ),
        heuristic_score=(
            record.heuristic_score
        ),
        ml_status=record.ml_status,
        ml_model_name=(
            record.ml_model_name
        ),
        ml_probability=(
            record.ml_probability
        ),
        ml_probability_percent=(
            convert_probability_to_percent(
                record.ml_probability
            )
        ),
        threat_intelligence_status=(
            record
            .threat_intelligence_status
        ),
        threat_intelligence_matched=(
            record
            .threat_intelligence_matched
        ),
        threat_intelligence_score=(
            record
            .threat_intelligence_score
        ),
        score_before_trust=(
            record.score_before_trust
        ),
        trust_adjustment=(
            record.trust_adjustment
        ),
        final_score=record.final_score,
        risk_level=record.risk_level,
        verdict=record.verdict,
        analyzer_version=(
            record.analyzer_version
        ),
        evidence=list(
            record.evidence or []
        ),
        trust_signals=list(
            record.trust_signals or []
        ),
        threat_intelligence_providers=dict(
            record
            .threat_intelligence_providers
            or {}
        ),
    )


def list_url_analyses(
    *,
    database: Session,
    page: int = 1,
    page_size: int = 20,
    risk_level: str | None = None,
    domain_query: str | None = None,
) -> UrlAnalysisHistoryPage:
    """
    Возвращает одну страницу истории.

    Поддерживаются:
    - пагинация;
    - фильтр по уровню риска;
    - поиск по hostname;
    - поиск по зарегистрированному домену;
    - ввод полного URL вместо домена.
    """

    normalized_page = max(
        1,
        int(page),
    )

    normalized_page_size = max(
        1,
        min(
            int(page_size),
            100,
        ),
    )

    normalized_risk_level = (
        normalize_history_risk_level(
            risk_level
        )
    )

    normalized_domain_query = (
        normalize_domain_search_query(
            domain_query
        )
    )

    conditions = []

    if normalized_risk_level is not None:
        conditions.append(
            UrlAnalysisRecord.risk_level
            == normalized_risk_level
        )

    if normalized_domain_query:
        search_pattern = (
            f"%{normalized_domain_query}%"
        )

        conditions.append(
            or_(
                UrlAnalysisRecord
                .hostname
                .ilike(search_pattern),

                UrlAnalysisRecord
                .registered_domain
                .ilike(search_pattern),
            )
        )

    count_statement = select(
        func.count(
            UrlAnalysisRecord.id
        )
    )

    if conditions:
        count_statement = (
            count_statement.where(
                *conditions
            )
        )

    total_items_result = database.execute(
        count_statement
    ).scalar_one()

    total_items = int(
        total_items_result or 0
    )

    total_pages = max(
        1,
        math.ceil(
            total_items
            / normalized_page_size
        ),
    )

    current_page = min(
        normalized_page,
        total_pages,
    )

    offset = (
        current_page - 1
    ) * normalized_page_size

    records_statement = (
        select(
            UrlAnalysisRecord
        )
        .order_by(
            UrlAnalysisRecord
            .created_at
            .desc(),
            UrlAnalysisRecord
            .id
            .desc(),
        )
    )

    if conditions:
        records_statement = (
            records_statement.where(
                *conditions
            )
        )

    records_statement = (
        records_statement
        .offset(offset)
        .limit(
            normalized_page_size
        )
    )

    records = (
        database.execute(
            records_statement
        )
        .scalars()
        .all()
    )

    history_items = [
        record_to_history_item(
            record
        )
        for record in records
    ]

    return UrlAnalysisHistoryPage(
        items=history_items,
        page=current_page,
        page_size=(
            normalized_page_size
        ),
        total_items=total_items,
        total_pages=total_pages,
    )


def get_url_analysis_by_id(
    *,
    database: Session,
    analysis_id: str,
) -> UrlAnalysisHistoryDetail | None:
    """
    Возвращает сохранённый анализ по UUID.
    """

    prepared_analysis_id = str(
        analysis_id
    ).strip()

    if not prepared_analysis_id:
        return None

    record = database.get(
        UrlAnalysisRecord,
        prepared_analysis_id,
    )

    if record is None:
        return None

    return record_to_history_detail(
        record
    )