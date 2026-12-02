from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class FileAnalysisHistoryItem(
    BaseModel
):
    id: str

    created_at: datetime

    detected_type: str

    size_bytes: int

    final_score: int

    risk_level: str

    structural_score: int
    text_score: int
    url_score: int

    has_urls: bool
    url_count: int

    analysis_limited: bool


class FileAnalysisHistoryPage(
    BaseModel
):
    items: list[
        FileAnalysisHistoryItem
    ]

    page: int = Field(
        ge=1
    )

    page_size: int = Field(
        ge=1
    )

    total_items: int = Field(
        ge=0
    )

    total_pages: int = Field(
        ge=1
    )


class FileAnalysisHistoryDetail(
    BaseModel
):
    id: str

    created_at: datetime

    file_sha256: str

    detected_type: str

    extension: str | None

    size_bytes: int

    extension_matches_content: bool

    page_count: int

    extracted_text_length: int

    has_extractable_text: bool

    analysis_limited: bool

    has_javascript: bool

    has_open_action: bool

    has_additional_actions: bool

    has_launch_action: bool

    embedded_file_count: int

    structural_score: int

    text_score: int

    text_heuristic_score: int

    text_nlp_status: str | None

    text_nlp_score: int

    text_nlp_phishing_probability: (
        float | None
    )

    url_score: int

    has_urls: bool

    url_count: int

    final_score: int

    risk_level: str

    verdict: str

    analyzer_version: str

    structural_evidence: list[
        dict[str, Any]
    ]

    text_evidence: list[
        dict[str, Any]
    ]

    nlp_categories: list[
        dict[str, Any]
    ]

    url_results: list[
        dict[str, Any]
    ]