from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class UrlAnalysisHistoryItem(BaseModel):
    """
    Краткая запись для списка истории.
    """

    id: str
    created_at: datetime

    safe_url: str
    hostname: str
    registered_domain: str

    heuristic_score: int = Field(
        ge=0,
        le=100,
    )

    ml_probability_percent: float | None = Field(
        default=None,
        ge=0,
        le=100,
    )

    threat_intelligence_matched: bool

    final_score: int = Field(
        ge=0,
        le=100,
    )

    risk_level: Literal[
        "low",
        "medium",
        "high",
    ]

    verdict: str
    analyzer_version: str


class UrlAnalysisHistoryPage(BaseModel):
    """
    Одна страница истории.
    """

    items: list[
        UrlAnalysisHistoryItem
    ]

    page: int = Field(
        ge=1,
    )

    page_size: int = Field(
        ge=1,
        le=100,
    )

    total_items: int = Field(
        ge=0,
    )

    total_pages: int = Field(
        ge=1,
    )


class UrlAnalysisHistoryDetail(BaseModel):
    """
    Подробный сохранённый отчёт.
    """

    id: str
    created_at: datetime

    safe_url: str
    url_sha256: str

    hostname: str
    registered_domain: str

    heuristic_score: int

    ml_status: str
    ml_model_name: str | None
    ml_probability: float | None
    ml_probability_percent: float | None

    threat_intelligence_status: str
    threat_intelligence_matched: bool
    threat_intelligence_score: int | None

    score_before_trust: int
    trust_adjustment: int
    final_score: int

    risk_level: Literal[
        "low",
        "medium",
        "high",
    ]

    verdict: str
    analyzer_version: str

    evidence: list[
        dict[str, Any]
    ]

    trust_signals: list[
        dict[str, Any]
    ]

    threat_intelligence_providers: dict[
        str,
        str,
    ]