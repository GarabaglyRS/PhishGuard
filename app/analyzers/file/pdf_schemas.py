from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from app.analyzers.file.schemas import (
    FileEvidence,
    FileInspectionResult,
)
from app.analyzers.text.schemas import (
    EmbeddedUrlAnalysis,
    TextAnalysisResult,
)
from app.services.deep_analysis_recommendation_service import (
    DeepAnalysisRecommendation,
)


class ParsedPdfContent(BaseModel):
    """
    Результат безопасного разбора PDF
    до запуска Text/URL Analyzer.
    """

    page_count: int = Field(
        ge=0
    )

    extracted_text: str

    extracted_text_length: int = Field(
        ge=0
    )

    text_truncated: bool

    pages_with_text: int = Field(
        ge=0
    )

    text_extraction_error_count: int = Field(
        ge=0
    )

    has_extractable_text: bool

    encrypted: bool

    has_javascript: bool

    has_open_action: bool

    has_additional_actions: bool

    has_launch_action: bool

    embedded_file_count: int = Field(
        ge=0
    )

    annotation_urls: list[str] = Field(
        default_factory=list
    )


class PdfAnalysisResult(BaseModel):
    """
    Итоговый результат PDF Analyzer.
    """

    analysis_id: str | None = None

    inspection: FileInspectionResult

    page_count: int

    extracted_text_length: int

    text_truncated: bool

    pages_with_text: int

    text_extraction_error_count: int

    has_extractable_text: bool

    analysis_limited: bool

    has_javascript: bool

    has_open_action: bool

    has_additional_actions: bool

    has_launch_action: bool

    embedded_file_count: int

    structural_score: int = Field(
        ge=0,
        le=100,
    )

    text_score: int = Field(
        ge=0,
        le=100,
    )

    url_score: int = Field(
        ge=0,
        le=100,
    )

    score: int = Field(
        ge=0,
        le=100,
    )

    risk_level: Literal[
        "low",
        "medium",
        "high",
    ]

    verdict: Literal[
        "NO_STRONG_RISK",
        "SUSPICIOUS",
        "HIGH_RISK",
    ]

    summary: str

    structural_evidence: list[
        FileEvidence
    ] = Field(
        default_factory=list
    )

    text_analysis: (
        TextAnalysisResult
        | None
    ) = None

    urls: list[
        EmbeddedUrlAnalysis
    ] = Field(
        default_factory=list
    )

    url_count: int = Field(
        ge=0
    )

    # =====================================================
    # DEEP ANALYSIS RECOMMENDATION
    # =====================================================
    #
    # Пока это только рекомендация.
    # Сам Deep Analysis на данном этапе
    # ещё не запускается.
    #
    # None оставлен для совместимости
    # со старыми сохранёнными результатами
    # и тестовыми объектами.
    # =====================================================

    deep_analysis: (
        DeepAnalysisRecommendation
        | None
    ) = None

    analyzer_version: str = (
        "pdf-analyzer-1.0"
    )