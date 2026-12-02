from __future__ import annotations

from hashlib import sha256
from urllib.parse import urlunsplit

from sqlalchemy.orm import Session

from app.analyzers.url.schemas import (
    UrlAnalysisResult,
)
from app.db.models.analysis import (
    UrlAnalysisRecord,
)

from urllib.parse import urlsplit, urlunsplit

from app.analyzers.text.schemas import (
    EmbeddedUrlAnalysis,
    TextAnalysisResult,
)

from app.db.models.analysis import (
    TextAnalysisRecord,
    UrlAnalysisRecord,
)

def build_safe_url(
    result: UrlAnalysisResult,
) -> str:
    """
    Создаёт безопасную строку для истории.

    Не сохраняются:
    - путь;
    - параметры query;
    - fragment;
    - username;
    - password.
    """

    normalized = result.normalized

    if (
        normalized.is_ip
        and normalized.ip_version == 6
    ):
        hostname = (
            f"[{normalized.hostname}]"
        )
    else:
        hostname = normalized.hostname

    netloc = hostname

    if normalized.port is not None:
        netloc = (
            f"{netloc}:{normalized.port}"
        )

    return urlunsplit(
        (
            normalized.scheme,
            netloc,
            "/",
            "",
            "",
        )
    )


def calculate_url_sha256(
    result: UrlAnalysisResult,
) -> str:
    """
    Рассчитывает SHA-256 полного
    нормализованного URL.
    """

    normalized_bytes = (
        result
        .normalized
        .normalized_url
        .encode("utf-8")
    )

    return sha256(
        normalized_bytes
    ).hexdigest()


def save_url_analysis(
    *,
    result: UrlAnalysisResult,
    database: Session,
) -> UrlAnalysisRecord:
    """
    Сохраняет результат URL-анализа.
    """

    record = UrlAnalysisRecord(
        safe_url=build_safe_url(
            result
        ),
        url_sha256=calculate_url_sha256(
            result
        ),
        hostname=(
            result.normalized.hostname
        ),
        registered_domain=(
            result
            .normalized
            .registered_domain
        ),
        heuristic_score=(
            result.heuristic_score
        ),
        ml_status=(
            result.ml_analysis.status
        ),
        ml_model_name=(
            result.ml_analysis.model_name
        ),
        ml_probability=(
            result.ml_analysis.probability
        ),
        threat_intelligence_status=(
            result
            .threat_intelligence
            .status
        ),
        threat_intelligence_matched=(
            result
            .threat_intelligence
            .matched
        ),
        threat_intelligence_score=(
            result
            .threat_intelligence
            .risk_score
        ),
        score_before_trust=(
            result.score_before_trust
        ),
        trust_adjustment=(
            result.trust_adjustment
        ),
        final_score=result.score,
        risk_level=result.risk_level,
        verdict=result.verdict.value,
        analyzer_version=(
            result.analyzer_version
        ),
        evidence=[
            item.model_dump(
                mode="json"
            )
            for item in result.evidence
        ],
        trust_signals=[
            item.model_dump(
                mode="json"
            )
            for item
            in result.trust_signals
        ],
        threat_intelligence_providers=(
            result
            .threat_intelligence
            .provider_statuses
        ),
    )

    database.add(
        record
    )

    database.commit()

    database.refresh(
        record
    )

    return record

def build_safe_embedded_url(
    item: EmbeddedUrlAnalysis,
) -> str:
    """
    Удаляет путь, query, fragment и userinfo
    из URL перед сохранением в истории текста.
    """

    parsed = urlsplit(
        item.normalized_url
    )

    hostname = (
        parsed.hostname
        or item.hostname
    )

    if (
        hostname
        and ":" in hostname
        and not hostname.startswith("[")
    ):
        hostname = (
            f"[{hostname}]"
        )

    netloc = hostname or ""

    if parsed.port is not None:
        netloc = (
            f"{netloc}:{parsed.port}"
        )

    return urlunsplit(
        (
            parsed.scheme,
            netloc,
            "/",
            "",
            "",
        )
    )


def save_text_analysis(
    *,
    result: TextAnalysisResult,
    database: Session,
) -> TextAnalysisRecord:
    """
    Сохраняет текстовый анализ.

    Полное сообщение не сохраняется.
    """

    safe_url_results = [
        {
            "safe_url": (
                build_safe_embedded_url(
                    item
                )
            ),
            "hostname": item.hostname,
            "registered_domain": (
                item.registered_domain
            ),
            "score": item.score,
            "risk_level": (
                item.risk_level
            ),
            "verdict": item.verdict,
            "ml_probability_percent": (
                item
                .ml_probability_percent
            ),
            "threat_intelligence_matched": (
                item
                .threat_intelligence_matched
            ),
            "evidence_codes": (
                item.evidence_codes
            ),
        }
        for item in result.urls
    ]

    record = TextAnalysisRecord(
        text_sha256=(
            result.text_sha256
        ),
        text_length=(
            result.text_length
        ),
        word_count=(
            result.word_count
        ),
        heuristic_score=(
            result.text_score
        ),
        nlp_status=(
            result
            .nlp_analysis
            .status
        ),
        nlp_model_name=(
            result
            .nlp_analysis
            .model_name
        ),
        nlp_phishing_probability=(
            result
            .nlp_analysis
            .phishing_probability
        ),
        nlp_score=(
            result.nlp_score
        ),
        has_urls=(
            result.has_urls
        ),
        extracted_url_count=(
            result.extracted_url_count
        ),
        max_url_score=(
            result.url_score
        ),
        final_score=(
            result.score
        ),
        risk_level=(
            result.risk_level
        ),
        verdict=(
            result.verdict.value
        ),
        analyzer_version=(
            result.analyzer_version
        ),
        evidence=[
            item.model_dump(
                mode="json"
            )
            for item in result.evidence
        ],
        nlp_categories=[
            item.model_dump(
                mode="json"
            )
            for item
            in result
            .nlp_analysis
            .categories
        ],
        url_results=(
            safe_url_results
        ),
    )

    database.add(
        record
    )

    database.commit()

    database.refresh(
        record
    )

    return record