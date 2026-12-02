from __future__ import annotations

from typing import Literal

from pydantic import (
    BaseModel,
    Field,
)


class DeepFragmentAnalysisResult(
    BaseModel
):
    """
    Privacy-safe результат
    одного Deep-фрагмента.

    Сам текст фрагмента
    здесь намеренно отсутствует.
    """

    position_label: str

    source: str

    start: int = Field(
        ge=0
    )

    end: int = Field(
        ge=0
    )

    phishing_probability: float = Field(
        ge=0.0,
        le=1.0,
    )

    phishing_probability_percent: float = Field(
        ge=0.0,
        le=100.0,
    )

    risk_score: int = Field(
        ge=0,
        le=100,
    )

    predicted_phishing: bool


class DeepDocumentNlpResult(
    BaseModel
):
    """
    Privacy-safe результат
    Deep NLP документа.

    phishing_probability —
    document-level weighted score.

    strongest_fragment_probability —
    максимальный отдельный fragment score.

    Исходный текст документа
    и тексты фрагментов не сохраняются.
    """

    mode: Literal[
        "deep"
    ] = "deep"

    status: Literal[
        "available",
        "unavailable",
        "disabled",
        "empty",
    ]

    model_name: (
        str
        | None
    )

    phishing_probability: (
        float
        | None
    ) = Field(
        default=None,
        ge=0.0,
        le=1.0,
    )

    phishing_probability_percent: (
        float
        | None
    ) = Field(
        default=None,
        ge=0.0,
        le=100.0,
    )

    strongest_fragment_probability: (
        float
        | None
    ) = Field(
        default=None,
        ge=0.0,
        le=1.0,
    )

    strongest_fragment_probability_percent: (
        float
        | None
    ) = Field(
        default=None,
        ge=0.0,
        le=100.0,
    )

    phishing_threshold: (
        float
        | None
    ) = Field(
        default=None,
        ge=0.0,
        le=1.0,
    )

    strong_fragment_threshold: (
        float
        | None
    ) = Field(
        default=None,
        ge=0.0,
        le=1.0,
    )

    risk_score: (
        int
        | None
    ) = Field(
        default=None,
        ge=0,
        le=100,
    )

    decision: (
        Literal[
            "not_phishing",
            "uncertain",
            "phishing",
        ]
        | None
    )

    predicted_phishing: (
        bool
        | None
    )

    supporting_fragment_count: int = Field(
        ge=0
    )

    strong_fragment_count: int = Field(
        ge=0
    )

    uncertain_fragment_count: int = Field(
        ge=0
    )

    aggregation_method: (
        str
        | None
    )

    original_text_length: int = Field(
        ge=0
    )

    candidate_fragment_count: int = Field(
        ge=0
    )

    selected_fragment_count: int = Field(
        ge=0
    )

    selection_limited: bool

    fragments: list[
        DeepFragmentAnalysisResult
    ] = Field(
        default_factory=list
    )

    inference_seconds: float = Field(
        ge=0.0
    )

    message: str