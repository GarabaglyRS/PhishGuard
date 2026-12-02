# # from enum import Enum
# # from typing import Literal

# # from pydantic import BaseModel, Field


# # class Verdict(str, Enum):
# #     """
# #     Возможные результаты анализа URL.
# #     """

# #     LEGITIMATE = "LEGITIMATE"
# #     SUSPICIOUS = "SUSPICIOUS"
# #     PHISHING = "PHISHING"


# # class Evidence(BaseModel):
# #     """
# #     Один обнаруженный признак риска.

# #     Каждый признак имеет уникальный код, описание
# #     и количество баллов, которое он добавляет к риску.
# #     """

# #     code: str
# #     title: str
# #     description: str

# #     score: int = Field(
# #         ge=0,
# #         le=100,
# #         description="Вклад признака в итоговый риск",
# #     )

# #     severity: Literal[
# #         "info",
# #         "low",
# #         "medium",
# #         "high",
# #     ]


# # class NormalizedUrl(BaseModel):
# #     """
# #     Нормализованное представление URL.

# #     Эти данные используются всеми последующими
# #     анализаторами: эвристиками, ML и Threat Intelligence.
# #     """

# #     original_url: str
# #     normalized_url: str

# #     scheme: str
# #     hostname: str
# #     registered_domain: str

# #     path: str
# #     query: str
# #     port: int | None

# #     used_default_scheme: bool
# #     has_userinfo: bool

# #     is_ip: bool
# #     ip_version: int | None

# #     ip_is_private: bool
# #     ip_is_loopback: bool
# #     ip_is_reserved: bool

# #     subdomain_count: int


# # class UrlAnalysisRequest(BaseModel):
# #     """
# #     Тело API-запроса на проверку URL.
# #     """

# #     url: str = Field(
# #         min_length=1,
# #         max_length=2048,
# #         examples=["https://example.com"],
# #     )


# # class UrlAnalysisResult(BaseModel):
# #     """
# #     Итоговый результат эвристического анализа URL.
# #     """

# #     input_url: str
# #     normalized: NormalizedUrl

# #     score: int = Field(ge=0, le=100)

# #     risk_level: Literal[
# #         "low",
# #         "medium",
# #         "high",
# #     ]

# #     verdict: Verdict
# #     summary: str

# #     evidence: list[Evidence]

# #     analyzer_version: str = "url-heuristics-1.0"

# from enum import Enum
# from typing import Literal

# from pydantic import BaseModel, Field


# class Verdict(str, Enum):
#     """
#     Возможные результаты анализа URL.
#     """

#     LEGITIMATE = "LEGITIMATE"
#     SUSPICIOUS = "SUSPICIOUS"
#     PHISHING = "PHISHING"


# class Evidence(BaseModel):
#     """
#     Один обнаруженный признак риска.
#     """

#     code: str
#     title: str
#     description: str

#     score: int = Field(
#         ge=0,
#         le=100,
#         description=(
#             "Положительный вклад признака "
#             "в итоговый риск"
#         ),
#     )

#     severity: Literal[
#         "info",
#         "low",
#         "medium",
#         "high",
#     ]


# class TrustSignal(BaseModel):
#     """
#     Сигнал доверия из whitelist.

#     Whitelist не отключает анализ,
#     а только корректирует итоговый риск.
#     """

#     code: str
#     title: str
#     description: str

#     level: Literal[
#         "public",
#         "corporate",
#     ]

#     source: str

#     base_adjustment: int = Field(
#         ge=-100,
#         le=0,
#         description=(
#             "Исходное снижение риска "
#             "по политике списка"
#         ),
#     )

#     applied_adjustment: int = Field(
#         ge=-100,
#         le=0,
#         description=(
#             "Фактически применённое снижение"
#         ),
#     )


# class NormalizedUrl(BaseModel):
#     """
#     Нормализованное представление URL.
#     """

#     original_url: str
#     normalized_url: str

#     scheme: str
#     hostname: str
#     registered_domain: str

#     path: str
#     query: str
#     port: int | None

#     used_default_scheme: bool
#     has_userinfo: bool

#     is_ip: bool
#     ip_version: int | None

#     ip_is_private: bool
#     ip_is_loopback: bool
#     ip_is_reserved: bool

#     subdomain_count: int


# class UrlAnalysisRequest(BaseModel):
#     """
#     Тело API-запроса на проверку URL.
#     """

#     url: str = Field(
#         min_length=1,
#         max_length=2048,
#         examples=[
#             "https://example.com",
#         ],
#     )


# class UrlAnalysisResult(BaseModel):
#     """
#     Итоговый результат анализа URL.
#     """

#     input_url: str
#     normalized: NormalizedUrl

#     score_before_trust: int = Field(
#         ge=0,
#         le=100,
#     )

#     trust_adjustment: int = Field(
#         ge=-100,
#         le=0,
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

#     verdict: Verdict
#     summary: str

#     evidence: list[Evidence]
#     trust_signals: list[TrustSignal]

#     analyzer_version: str = (
#         "url-heuristics-brands-whitelist-1.2"
#     )
from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field


class Verdict(str, Enum):
    """
    Возможные результаты анализа URL.
    """

    LEGITIMATE = "LEGITIMATE"
    SUSPICIOUS = "SUSPICIOUS"
    PHISHING = "PHISHING"


class Evidence(BaseModel):
    """
    Один обнаруженный признак риска.
    """

    code: str
    title: str
    description: str

    score: int = Field(
        ge=0,
        le=100,
        description="Вклад признака в итоговый риск",
    )

    severity: Literal[
        "info",
        "low",
        "medium",
        "high",
    ]


class TrustSignal(BaseModel):
    """
    Сигнал доверия из точного whitelist-совпадения.

    Похожее написание никогда не создаёт TrustSignal.
    Оно считается признаком подделки.
    """

    code: str
    title: str
    description: str

    level: Literal[
        "public",
        "corporate",
    ]

    source: str

    base_adjustment: int = Field(
        ge=-100,
        le=0,
    )

    applied_adjustment: int = Field(
        ge=-100,
        le=0,
    )


class NormalizedUrl(BaseModel):
    """
    Нормализованное представление URL.
    """

    original_url: str
    normalized_url: str

    scheme: str

    # ASCII-представление, используемое DNS.
    hostname: str

    # Читаемое Unicode-представление.
    unicode_hostname: str

    registered_domain: str
    unicode_registered_domain: str

    path: str
    query: str
    port: int | None

    used_default_scheme: bool
    has_userinfo: bool

    is_ip: bool
    ip_version: int | None

    ip_is_private: bool
    ip_is_loopback: bool
    ip_is_reserved: bool

    subdomain_count: int

    is_internationalized: bool

    scripts: list[str]
    has_mixed_scripts: bool


class UrlAnalysisRequest(BaseModel):
    """
    Тело API-запроса.
    """

    url: str = Field(
        min_length=1,
        max_length=2048,
        examples=[
            "https://example.com",
        ],
    )

class MlAnalysisResult(BaseModel):
    """
    Результат машинного анализа URL.

    При ошибке probability остаётся None.
    Ошибка не превращается в нулевой риск.
    """

    status: Literal[
        "available",
        "unavailable",
    ]

    model_name: str | None
    feature_set: str | None

    probability: float | None = Field(
        default=None,
        ge=0.0,
        le=1.0,
    )

    probability_percent: float | None = Field(
        default=None,
        ge=0.0,
        le=100.0,
    )

    threshold: float | None = Field(
        default=None,
        ge=0.0,
        le=1.0,
    )

    predicted_phishing: bool | None

    model_version: str | None
    message: str

class ThreatIntelMatch(BaseModel):
    """
    Одно совпадение URL с индикатором угрозы.
    """

    indicator_type: Literal[
        "domain",
        "hostname",
        "url",
    ]

    indicator: str

    score: int = Field(
        ge=0,
        le=100,
    )

    source: str
    description: str


class ThreatIntelligenceResult(BaseModel):
    """
    Объединённый результат проверки URL
    по внешним и локальным TI-источникам.
    """

    status: Literal[
        "available",
        "unavailable",
    ]

    matched: bool

    risk_score: int | None = Field(
        default=None,
        ge=0,
        le=100,
    )

    matches: list[ThreatIntelMatch]

    # Источники, которые успешно
    # выполнили проверку.
    providers: list[str]

    # Техническое состояние каждого источника:
    # available, unavailable или disabled.
    provider_statuses: dict[str, str] = Field(
        default_factory=dict
    )

    # Понятные пояснения по каждому источнику.
    provider_messages: dict[str, str] = Field(
        default_factory=dict
    )

    message: str

    
class UrlAnalysisResult(BaseModel):
    """
    Итоговый результат URL-анализа.
    """

    input_url: str
    analysis_id: str | None = None
    normalized: NormalizedUrl

    heuristic_score: int = Field(
        ge=0,
        le=100,
    )

    ml_analysis: MlAnalysisResult
    threat_intelligence: ThreatIntelligenceResult

    score_before_trust: int = Field(
        ge=0,
        le=100,
    )

    trust_adjustment: int = Field(
        ge=-100,
        le=0,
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

    verdict: Verdict
    summary: str

    evidence: list[Evidence]
    trust_signals: list[TrustSignal]

    analyzer_version: str = (
        "url-heuristics-ml-whitelist-1.5"
    )