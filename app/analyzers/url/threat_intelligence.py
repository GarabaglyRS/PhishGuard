from __future__ import annotations

import csv
import logging

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from app.analyzers.url.google_safe_browsing import (
    analyze_url_with_google_safe_browsing,
    clear_google_safe_browsing_cache,
)
from app.analyzers.url.normalizer import (
    UrlNormalizationError,
    normalize_url,
)
from app.analyzers.url.schemas import (
    NormalizedUrl,
    ThreatIntelMatch,
    ThreatIntelligenceResult,
)


logger = logging.getLogger(
    __name__
)


PROJECT_ROOT = Path(__file__).resolve().parents[3]

LOCAL_INDICATORS_PATH = (
    PROJECT_ROOT
    / "data"
    / "reference"
    / "local_threat_indicators.csv"
)


ALLOWED_INDICATOR_TYPES = {
    "domain",
    "hostname",
    "url",
}


@dataclass(frozen=True)
class LocalThreatIndicator:
    """
    Одна запись локального списка угроз.
    """

    indicator_type: str
    indicator: str
    score: int
    source: str
    description: str


def normalize_domain_indicator(
    value: str,
) -> str | None:
    """
    Нормализует домен или hostname.
    """

    prepared = (
        str(value)
        .strip()
        .lower()
        .rstrip(".")
    )

    if not prepared:
        return None

    try:
        return (
            prepared
            .encode("idna")
            .decode("ascii")
            .lower()
        )

    except UnicodeError:
        return None


def normalize_url_indicator(
    value: str,
) -> str | None:
    """
    Нормализует полный URL.
    """

    try:
        result = normalize_url(
            str(value)
        )

        return result.normalized_url

    except UrlNormalizationError:
        return None


def parse_score(
    raw_score: str,
) -> int:
    """
    Преобразует балл в диапазон 0–100.
    """

    try:
        score = int(
            str(raw_score).strip()
        )

    except ValueError:
        return 100

    return max(
        0,
        min(
            score,
            100,
        ),
    )


@lru_cache(maxsize=1)
def load_local_threat_indicators(
) -> tuple[LocalThreatIndicator, ...]:
    """
    Загружает локальные индикаторы.
    """

    if not LOCAL_INDICATORS_PATH.exists():
        return tuple()

    indicators: list[
        LocalThreatIndicator
    ] = []

    seen: set[
        tuple[str, str]
    ] = set()

    with LOCAL_INDICATORS_PATH.open(
        mode="r",
        encoding="utf-8-sig",
        newline="",
    ) as file:
        reader = csv.DictReader(
            file
        )

        required_columns = {
            "indicator_type",
            "indicator",
            "score",
            "source",
            "description",
            "active",
        }

        actual_columns = set(
            reader.fieldnames or []
        )

        missing_columns = (
            required_columns
            - actual_columns
        )

        if missing_columns:
            raise ValueError(
                "В local_threat_indicators.csv "
                "отсутствуют столбцы: "
                + ", ".join(
                    sorted(
                        missing_columns
                    )
                )
            )

        for row in reader:
            active = str(
                row.get(
                    "active",
                    "",
                )
            ).strip().lower()

            if active not in {
                "true",
                "1",
                "yes",
            }:
                continue

            indicator_type = str(
                row.get(
                    "indicator_type",
                    "",
                )
            ).strip().lower()

            if (
                indicator_type
                not in ALLOWED_INDICATOR_TYPES
            ):
                continue

            raw_indicator = str(
                row.get(
                    "indicator",
                    "",
                )
            )

            if indicator_type == "url":
                indicator = (
                    normalize_url_indicator(
                        raw_indicator
                    )
                )

            else:
                indicator = (
                    normalize_domain_indicator(
                        raw_indicator
                    )
                )

            if not indicator:
                continue

            key = (
                indicator_type,
                indicator,
            )

            if key in seen:
                continue

            seen.add(
                key
            )

            indicators.append(
                LocalThreatIndicator(
                    indicator_type=(
                        indicator_type
                    ),
                    indicator=indicator,
                    score=parse_score(
                        str(
                            row.get(
                                "score",
                                "100",
                            )
                        )
                    ),
                    source=str(
                        row.get(
                            "source",
                            "local",
                        )
                    ).strip(),
                    description=str(
                        row.get(
                            "description",
                            "",
                        )
                    ).strip(),
                )
            )

    return tuple(
        indicators
    )


def clear_local_threat_cache() -> None:
    """
    Очищает кэш локального списка.
    """

    load_local_threat_indicators.cache_clear()


def clear_threat_intelligence_cache() -> None:
    """
    Очищает кэш всех TI-провайдеров.
    """

    clear_local_threat_cache()
    clear_google_safe_browsing_cache()


def indicator_matches_url(
    *,
    indicator: LocalThreatIndicator,
    url: NormalizedUrl,
) -> bool:
    """
    Проверяет локальный индикатор.
    """

    if indicator.indicator_type == "url":
        return (
            url.normalized_url
            == indicator.indicator
        )

    if indicator.indicator_type == "hostname":
        return (
            url.hostname
            == indicator.indicator
        )

    if indicator.indicator_type == "domain":
        return (
            url.hostname
            == indicator.indicator
            or url.hostname.endswith(
                f".{indicator.indicator}"
            )
        )

    return False


def analyze_with_local_indicators(
    url: NormalizedUrl,
) -> tuple[
    str,
    list[ThreatIntelMatch],
    str,
]:
    """
    Выполняет проверку по локальной базе.
    """

    if not LOCAL_INDICATORS_PATH.exists():
        return (
            "unavailable",
            [],
            (
                "Файл локальных индикаторов "
                "не найден."
            ),
        )

    try:
        indicators = (
            load_local_threat_indicators()
        )

    except Exception:
        logger.exception(
            "Не удалось загрузить "
            "локальные индикаторы."
        )

        return (
            "unavailable",
            [],
            (
                "Не удалось загрузить "
                "локальную базу угроз."
            ),
        )

    matches: list[
        ThreatIntelMatch
    ] = []

    for indicator in indicators:
        if not indicator_matches_url(
            indicator=indicator,
            url=url,
        ):
            continue

        matches.append(
            ThreatIntelMatch(
                indicator_type=(
                    indicator.indicator_type
                ),
                indicator=(
                    indicator.indicator
                ),
                score=indicator.score,
                source=indicator.source,
                description=(
                    indicator.description
                ),
            )
        )

    if matches:
        return (
            "available",
            matches,
            (
                "URL найден в локальной "
                "базе индикаторов."
            ),
        )

    return (
        "available",
        [],
        (
            "Совпадений с локальными "
            "индикаторами не найдено."
        ),
    )


def analyze_url_with_threat_intelligence(
    url: NormalizedUrl,
) -> ThreatIntelligenceResult:
    """
    Объединяет локальную TI-базу
    и Google Safe Browsing.

    Ошибка одного провайдера не отключает
    результаты остальных источников.
    """

    (
        local_status,
        local_matches,
        local_message,
    ) = analyze_with_local_indicators(
        url
    )

    google_result = (
        analyze_url_with_google_safe_browsing(
            url
        )
    )

    matches = [
        *local_matches,
        *google_result.matches,
    ]

    matches.sort(
        key=lambda item: item.score,
        reverse=True,
    )

    provider_statuses = {
        "local_indicators": (
            local_status
        ),
        "google_safe_browsing_v5": (
            google_result.status
        ),
    }

    provider_messages = {
        "local_indicators": (
            local_message
        ),
        "google_safe_browsing_v5": (
            google_result.message
        ),
    }

    providers = [
        provider_name
        for provider_name, provider_status
        in provider_statuses.items()
        if provider_status == "available"
    ]

    if matches:
        risk_score = max(
            item.score
            for item in matches
        )

        message = (
            "URL найден как минимум "
            "в одном источнике "
            "Threat Intelligence."
        )

    else:
        risk_score = None

        message = (
            "Совпадений в доступных "
            "TI-источниках не найдено. "
            "Это не гарантирует "
            "безопасность URL."
        )

    overall_status = (
        "available"
        if providers
        else "unavailable"
    )

    return ThreatIntelligenceResult(
        status=overall_status,
        matched=bool(
            matches
        ),
        risk_score=risk_score,
        matches=matches,
        providers=providers,
        provider_statuses=(
            provider_statuses
        ),
        provider_messages=(
            provider_messages
        ),
        message=message,
    )