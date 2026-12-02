# from __future__ import annotations

# from enum import Enum
# from typing import Literal

# from pydantic import BaseModel, Field


# class TextVerdict(str, Enum):
#     """
#     Итоговый вердикт Text Analyzer.
#     """

#     LEGITIMATE = "LEGITIMATE"
#     SUSPICIOUS = "SUSPICIOUS"
#     PHISHING = "PHISHING"


# class TextEvidence(BaseModel):
#     """
#     Один обнаруженный признак
#     социальной инженерии.
#     """

#     code: str

#     category: Literal[
#         "urgency",
#         "threat",
#         "authority",
#         "secrecy",
#         "credentials",
#         "financial",
#         "reward",
#         "action",
#     ]

#     title: str
#     description: str

#     score: int = Field(
#         ge=0,
#         le=100,
#     )

#     severity: Literal[
#         "low",
#         "medium",
#         "high",
#     ]

#     matched_fragments: list[str] = Field(
#         default_factory=list
#     )


# class EmbeddedUrlAnalysis(BaseModel):
#     """
#     Краткий результат анализа URL,
#     извлечённого из сообщения.
#     """

#     input_url: str
#     normalized_url: str

#     hostname: str
#     registered_domain: str

#     score: int = Field(
#         ge=0,
#         le=100,
#     )

#     risk_level: Literal[
#         "low",
#         "medium",
#         "high",
#     ]

#     verdict: str
#     summary: str

#     ml_probability_percent: float | None = Field(
#         default=None,
#         ge=0,
#         le=100,
#     )

#     threat_intelligence_matched: bool

#     evidence_codes: list[str] = Field(
#         default_factory=list
#     )


# class TextAnalysisRequest(BaseModel):
#     """
#     Запрос API текстового анализа.
#     """

#     text: str = Field(
#         min_length=1,
#         max_length=20_000,
#         examples=[
#             (
#                 "Срочно подтвердите учётную запись "
#                 "по ссылке https://example.com"
#             )
#         ],
#     )


# class TextAnalysisResult(BaseModel):
#     """
#     Итоговый результат анализа сообщения.
#     """

#     text_sha256: str

#     text_length: int = Field(
#         ge=0,
#     )

#     word_count: int = Field(
#         ge=0,
#     )

#     extracted_url_count: int = Field(
#         ge=0,
#     )

#     text_score: int = Field(
#         ge=0,
#         le=100,
#     )

#     url_score: int = Field(
#         ge=0,
#         le=100,
#     )

#     score: int = Field(
#         ge=0,
#         le=100,
#     )

#     risk_level: Literal[
#         "low",
#         "medium",
#         "high",
#     ]

#     verdict: TextVerdict
#     summary: str

#     evidence: list[TextEvidence]

#     urls: list[EmbeddedUrlAnalysis]

#     analyzer_version: str = (
#         "text-rules-url-1.0"
#     )

from __future__ import annotations

from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field


class TextVerdict(str, Enum):
    LEGITIMATE = "LEGITIMATE"
    SUSPICIOUS = "SUSPICIOUS"
    PHISHING = "PHISHING"


class TextEvidence(BaseModel):
    code: str

    category: Literal[
        "urgency",
        "threat",
        "authority",
        "secrecy",
        "credentials",
        "financial",
        "reward",
        "action",
    ]

    title: str
    description: str

    score: int = Field(
        ge=0,
        le=100,
    )

    severity: Literal[
        "low",
        "medium",
        "high",
    ]

    matched_fragments: list[str] = Field(
        default_factory=list
    )


class NlpCategoryResult(BaseModel):
    """
    Одна семантическая категория NLP.
    """

    code: str
    label: str

    score: float = Field(
        ge=0.0,
        le=1.0,
    )

    score_percent: float = Field(
        ge=0.0,
        le=100.0,
    )

    detected: bool


class TextNlpAnalysisResult(BaseModel):
    """
    Результат zero-shot NLP-анализа.
    """

    status: Literal[
        "available",
        "unavailable",
        "disabled",
    ]

    model_name: str | None

    phishing_probability: float | None = Field(
        default=None,
        ge=0.0,
        le=1.0,
    )

    phishing_probability_percent: float | None = Field(
        default=None,
        ge=0.0,
        le=100.0,
    )

    phishing_threshold: float | None = Field(
        default=None,
        ge=0.0,
        le=1.0,
    )

    risk_score: int | None = Field(
        default=None,
        ge=0,
        le=100,
    )

    predicted_phishing: bool | None

    categories: list[
        NlpCategoryResult
    ] = Field(
        default_factory=list
    )

    text_truncated: bool = False

    message: str


class EmbeddedUrlAnalysis(BaseModel):
    input_url: str
    normalized_url: str

    hostname: str
    registered_domain: str

    score: int = Field(
        ge=0,
        le=100,
    )

    risk_level: Literal[
        "low",
        "medium",
        "high",
    ]

    verdict: str
    summary: str

    ml_probability_percent: float | None = Field(
        default=None,
        ge=0,
        le=100,
    )

    threat_intelligence_matched: bool

    evidence_codes: list[str] = Field(
        default_factory=list
    )


class TextAnalysisRequest(BaseModel):
    text: str = Field(
        min_length=1,
        max_length=20_000,
    )


class TextAnalysisResult(BaseModel):
    """
    Итоговый текстовый анализ.
    """

    analysis_id: str | None = None

    text_sha256: str

    text_length: int = Field(
        ge=0,
    )

    word_count: int = Field(
        ge=0,
    )

    extracted_url_count: int = Field(
        ge=0,
    )

    has_urls: bool

    # Эвристическая часть.
    text_score: int = Field(
        ge=0,
        le=100,
    )

    # NLP-компонент.
    nlp_score: int = Field(
        ge=0,
        le=100,
    )

    # Максимальный риск найденных URL.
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

    verdict: TextVerdict
    summary: str

    evidence: list[TextEvidence]

    nlp_analysis: TextNlpAnalysisResult

    urls: list[
        EmbeddedUrlAnalysis
    ]

    analyzer_version: str = (
        "text-rules-nlp-url-2.0"
    )