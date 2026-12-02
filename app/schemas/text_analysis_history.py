from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class TextAnalysisHistoryItem(BaseModel):
    id: str
    created_at: datetime

    text_length: int
    word_count: int

    heuristic_score: int

    nlp_probability_percent: float | None

    nlp_score: int

    has_urls: bool
    extracted_url_count: int

    max_url_score: int

    final_score: int

    risk_level: Literal[
        "low",
        "medium",
        "high",
    ]

    verdict: str


class TextAnalysisHistoryPage(BaseModel):
    items: list[
        TextAnalysisHistoryItem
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


class TextAnalysisHistoryDetail(BaseModel):
    id: str
    created_at: datetime

    text_sha256: str

    text_length: int
    word_count: int

    heuristic_score: int

    nlp_status: str
    nlp_model_name: str | None

    nlp_probability_percent: float | None
    nlp_score: int

    has_urls: bool
    extracted_url_count: int
    max_url_score: int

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

    nlp_categories: list[
        dict[str, Any]
    ]

    url_results: list[
        dict[str, Any]
    ]