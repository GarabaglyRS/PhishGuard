from __future__ import annotations

from typing import Any
from urllib.parse import (
    urlsplit,
    urlunsplit,
)

from sqlalchemy.orm import Session

from app.analyzers.file.ooxml_schemas import (
    OoxmlAnalysisResult,
)
from app.analyzers.file.pdf_schemas import (
    PdfAnalysisResult,
)
from app.db.models.analysis import (
    FileAnalysisRecord,
)


FileAnalysisResult = (
    PdfAnalysisResult
    | OoxmlAnalysisResult
)


def build_safe_file_url(
    normalized_url: str,
) -> str:
    """
    Для истории сохраняем только origin:

        https://example.com/

    Path, query, fragment и userinfo
    не сохраняются.
    """

    try:
        parsed = urlsplit(
            normalized_url
        )

    except ValueError:
        return ""

    if (
        not parsed.scheme
        or not parsed.hostname
    ):
        return ""

    hostname = (
        parsed.hostname
        .lower()
    )

    if ":" in hostname:
        hostname = (
            f"[{hostname}]"
        )

    netloc = hostname

    try:
        if parsed.port is not None:
            netloc = (
                f"{netloc}:"
                f"{parsed.port}"
            )

    except ValueError:
        pass

    return urlunsplit(
        (
            parsed.scheme.lower(),
            netloc,
            "/",
            "",
            "",
        )
    )


def sanitize_file_evidence(
    evidence,
) -> list[dict]:
    """
    Сохраняет только технические
    признаки без пользовательских
    фрагментов текста.
    """

    return [
        {
            "code": item.code,
            "category": item.category,
            "title": item.title,
            "score": item.score,
            "severity": item.severity,
        }
        for item in evidence
    ]


def build_safe_file_url_results(
    result: FileAnalysisResult,
) -> list[dict]:

    safe_results: list[
        dict
    ] = []

    for item in result.urls:

        verdict = getattr(
            item.verdict,
            "value",
            str(
                item.verdict
            ),
        )

        safe_results.append(
            {
                "safe_url": (
                    build_safe_file_url(
                        item.normalized_url
                    )
                ),

                "hostname": (
                    item.hostname
                ),

                "registered_domain": (
                    item.registered_domain
                ),

                "score": (
                    item.score
                ),

                "risk_level": (
                    item.risk_level
                ),

                "verdict": verdict,

                "ml_probability_percent": (
                    item.ml_probability_percent
                ),

                "threat_intelligence_matched": (
                    item
                    .threat_intelligence_matched
                ),
            }
        )

    return safe_results


def build_safe_nlp_categories(
    result: FileAnalysisResult,
) -> list[dict]:

    if (
        result.text_analysis
        is None
    ):
        return []

    categories = (
        result
        .text_analysis
        .nlp_analysis
        .categories
    )

    return [
        {
            "label": getattr(
                item,
                "label",
                "",
            ),

            "score_percent": getattr(
                item,
                "score_percent",
                None,
            ),

            "detected": getattr(
                item,
                "detected",
                False,
            ),
        }
        for item
        in categories
    ]


def _text_fields(
    result: FileAnalysisResult,
) -> dict[str, Any]:

    text_analysis = (
        result.text_analysis
    )

    if text_analysis is None:
        return {
            "text_heuristic_score": 0,
            "text_nlp_status": None,
            "text_nlp_score": 0,
            "text_nlp_phishing_probability": None,
            "text_evidence": [],
        }

    return {
        "text_heuristic_score": (
            text_analysis.text_score
        ),

        "text_nlp_status": (
            text_analysis
            .nlp_analysis
            .status
        ),

        "text_nlp_score": (
            text_analysis.nlp_score
        ),

        "text_nlp_phishing_probability": (
            getattr(
                text_analysis.nlp_analysis,
                "phishing_probability",
                None,
            )
        ),

        "text_evidence": [
            {
                "code": item.code,
                "category": item.category,
                "title": item.title,
                "score": item.score,
                "severity": item.severity,
            }
            for item
            in text_analysis.evidence
        ],
    }


def _save_file_analysis(
    *,
    result: FileAnalysisResult,
    database: Session,
    page_count: int,
    has_javascript: bool,
    has_open_action: bool,
    has_additional_actions: bool,
    has_launch_action: bool,
    embedded_file_count: int,
) -> FileAnalysisRecord:
    """
    Общая privacy-safe persistence
    для PDF / DOCX / XLSX.

    Исходные байты, filename
    и извлечённый текст не сохраняются.
    """

    text_fields = (
        _text_fields(
            result
        )
    )

    verdict = getattr(
        result.verdict,
        "value",
        str(
            result.verdict
        ),
    )

    record = FileAnalysisRecord(
        file_sha256=(
            result.inspection.sha256
        ),

        detected_type=(
            result.inspection.detected_type
        ),

        extension=(
            result.inspection.extension
        ),

        size_bytes=(
            result.inspection.size_bytes
        ),

        extension_matches_content=(
            result
            .inspection
            .extension_matches_content
        ),

        page_count=(
            page_count
        ),

        extracted_text_length=(
            result.extracted_text_length
        ),

        has_extractable_text=(
            result.has_extractable_text
        ),

        analysis_limited=(
            result.analysis_limited
        ),

        has_javascript=(
            has_javascript
        ),

        has_open_action=(
            has_open_action
        ),

        has_additional_actions=(
            has_additional_actions
        ),

        has_launch_action=(
            has_launch_action
        ),

        embedded_file_count=(
            embedded_file_count
        ),

        structural_score=(
            result.structural_score
        ),

        text_score=(
            result.text_score
        ),

        text_heuristic_score=(
            text_fields[
                "text_heuristic_score"
            ]
        ),

        text_nlp_status=(
            text_fields[
                "text_nlp_status"
            ]
        ),

        text_nlp_score=(
            text_fields[
                "text_nlp_score"
            ]
        ),

        text_nlp_phishing_probability=(
            text_fields[
                "text_nlp_phishing_probability"
            ]
        ),

        url_score=(
            result.url_score
        ),

        has_urls=(
            result.url_count > 0
        ),

        url_count=(
            result.url_count
        ),

        final_score=(
            result.score
        ),

        risk_level=(
            result.risk_level
        ),

        verdict=(
            verdict
        ),

        analyzer_version=(
            result.analyzer_version
        ),

        structural_evidence=(
            sanitize_file_evidence(
                result.structural_evidence
            )
        ),

        text_evidence=(
            text_fields[
                "text_evidence"
            ]
        ),

        nlp_categories=(
            build_safe_nlp_categories(
                result
            )
        ),

        url_results=(
            build_safe_file_url_results(
                result
            )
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


def save_pdf_analysis(
    *,
    result: PdfAnalysisResult,
    database: Session,
) -> FileAnalysisRecord:
    """
    Сохраняет privacy-safe PDF Fast.
    """

    return _save_file_analysis(
        result=result,
        database=database,

        page_count=(
            result.page_count
        ),

        has_javascript=(
            result.has_javascript
        ),

        has_open_action=(
            result.has_open_action
        ),

        has_additional_actions=(
            result.has_additional_actions
        ),

        has_launch_action=(
            result.has_launch_action
        ),

        embedded_file_count=(
            result.embedded_file_count
        ),
    )


def save_ooxml_analysis(
    *,
    result: OoxmlAnalysisResult,
    database: Session,
) -> FileAnalysisRecord:
    """
    Сохраняет privacy-safe DOCX/XLSX Fast.

    Существующая таблица FileAnalysisRecord
    переиспользуется без миграции БД.

    PDF-специфичные поля заполняются
    нейтральными значениями.

    embedded_file_count используется
    для количества embedded/OLE объектов,
    чтобы существующая Deep Recommendation
    могла работать единообразно.
    """

    return _save_file_analysis(
        result=result,
        database=database,

        page_count=0,

        has_javascript=False,
        has_open_action=False,
        has_additional_actions=False,
        has_launch_action=False,

        embedded_file_count=(
            result.embedded_object_count
        ),
    )
