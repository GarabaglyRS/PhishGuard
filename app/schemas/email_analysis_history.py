from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class EmailAnalysisHistoryItem(
    BaseModel
):
    id: str

    created_at: datetime

    sender_domains: list[str]

    header_score: int
    text_score: int
    url_score: int
    attachment_score: int

    final_score: int

    risk_level: str
    verdict: str

    has_urls: bool
    url_count: int

    has_attachments: bool
    attachment_count: int


class EmailAnalysisHistoryPage(
    BaseModel
):
    items: list[
        EmailAnalysisHistoryItem
    ]

    page: int = Field(
        ge=1
    )

    page_size: int = Field(
        ge=1,
        le=100,
    )

    total_items: int = Field(
        ge=0
    )

    total_pages: int = Field(
        ge=1
    )


class EmailAnalysisHistoryDetail(
    BaseModel
):
    id: str

    created_at: datetime

    eml_sha256: str

    subject_sha256: str | None
    subject_length: int

    sender_domains: list[str]

    reply_to_domains: list[str]

    return_path_domains: list[str]

    spf_results: list[str]

    dkim_results: list[str]

    dmarc_results: list[str]

    received_header_count: int

    header_score: int
    text_score: int

    text_heuristic_score: int

    text_nlp_status: str | None
    text_nlp_score: int

    text_nlp_phishing_score: (
        float | None
    )

    url_score: int

    has_urls: bool
    url_count: int

    attachment_score: int

    has_attachments: bool
    attachment_count: int

    final_score: int

    risk_level: str
    verdict: str

    analyzer_version: str

    header_evidence: list[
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

    attachment_results: list[
        dict[str, Any]
    ]

    attachment_evidence: list[
        dict[str, Any]
    ]