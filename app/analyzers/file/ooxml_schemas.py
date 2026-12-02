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


OfficeDocumentType = Literal[
    "docx",
    "xlsx",
]


class ParsedOoxmlContent(BaseModel):
    """
    Privacy-safe результат статического
    разбора OOXML до запуска Fast NLP/URL.

    Исходный текст существует только
    в памяти текущего анализа.
    """

    document_type: OfficeDocumentType

    extracted_text: str

    extracted_text_length: int = Field(
        ge=0
    )

    text_truncated: bool

    has_extractable_text: bool

    external_relationship_count: int = Field(
        ge=0
    )

    external_non_http_relationship_count: int = Field(
        ge=0
    )

    embedded_object_count: int = Field(
        ge=0
    )

    hidden_sheet_count: int = Field(
        ge=0
    )

    external_link_count: int = Field(
        ge=0
    )

    urls: list[str] = Field(
        default_factory=list
    )


class OoxmlAnalysisResult(BaseModel):
    """
    Fast-результат анализа DOCX/XLSX.

    Поля structural/text/url совместимы
    с общей File/Deep архитектурой.
    """

    analysis_id: str | None = None

    inspection: FileInspectionResult

    document_type: OfficeDocumentType

    extracted_text_length: int = Field(
        ge=0
    )

    text_truncated: bool

    has_extractable_text: bool

    analysis_limited: bool

    external_relationship_count: int = Field(
        ge=0
    )

    external_non_http_relationship_count: int = Field(
        ge=0
    )

    embedded_object_count: int = Field(
        ge=0
    )

    hidden_sheet_count: int = Field(
        ge=0
    )

    external_link_count: int = Field(
        ge=0
    )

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

    deep_analysis: (
        DeepAnalysisRecommendation
        | None
    ) = None

    analyzer_version: str = (
        "ooxml-analyzer-1.0"
    )
