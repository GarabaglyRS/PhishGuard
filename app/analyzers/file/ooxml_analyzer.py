from __future__ import annotations

import re

from app.analyzers.file.document_text_analyzer import (
    analyze_document_text,
)
from app.analyzers.file.inspector import (
    inspect_file,
)
from app.analyzers.file.ooxml_parser import (
    parse_ooxml_content,
)
from app.analyzers.file.ooxml_schemas import (
    OoxmlAnalysisResult,
)
from app.analyzers.file.schemas import (
    FileEvidence,
)
from app.analyzers.text.analyzer import (
    analyze_embedded_url,
)
from app.analyzers.url.normalizer import (
    UrlNormalizationError,
    normalize_url,
)
from app.services.deep_analysis_recommendation_service import (
    calculate_deep_analysis_recommendation,
)
from app.services.file_risk_engine import (
    calculate_file_risk,
)
from app.services.text_risk_engine import (
    calculate_combined_text_risk,
)


MAX_OOXML_TEXT_FOR_FAST_NLP_CHARS = 3500

MAX_OOXML_URLS_FOR_ANALYSIS = 12


HTTP_URL_PATTERN = re.compile(
    r"https?://[^\s<>\"'\]\[()]+",
    flags=re.IGNORECASE,
)


def _sample_text(
    text: str,
) -> tuple[
    str,
    bool,
]:

    prepared = (
        text
        or ""
    ).strip()

    if (
        len(
            prepared
        )
        <= MAX_OOXML_TEXT_FOR_FAST_NLP_CHARS
    ):
        return (
            prepared,
            False,
        )

    separator = "\n\n"

    available = (
        MAX_OOXML_TEXT_FOR_FAST_NLP_CHARS
        - len(
            separator
        )
        * 2
    )

    first_size = (
        available
        // 3
    )

    middle_size = (
        available
        // 3
    )

    last_size = (
        available
        - first_size
        - middle_size
    )

    middle_start = max(
        (
            len(
                prepared
            )
            // 2
        )
        - (
            middle_size
            // 2
        ),
        0,
    )

    return (
        separator.join(
            (
                prepared[
                    :first_size
                ],

                prepared[
                    middle_start:
                    middle_start
                    + middle_size
                ],

                prepared[
                    -last_size:
                ],
            )
        ),
        True,
    )


def _strip_urls(
    text: str,
) -> str:

    return HTTP_URL_PATTERN.sub(
        " [URL] ",
        text,
    )


def _analyze_urls(
    raw_urls: list[str],
):
    results = []

    normalized_seen: set[str] = set()

    for raw_url in raw_urls[
        :MAX_OOXML_URLS_FOR_ANALYSIS
    ]:

        try:
            normalized = normalize_url(
                raw_url
            )

        except UrlNormalizationError:
            continue

        if (
            normalized.normalized_url
            in normalized_seen
        ):
            continue

        try:
            analyzed = (
                analyze_embedded_url(
                    raw_url
                )
            )

        except UrlNormalizationError:
            continue

        normalized_seen.add(
            analyzed.normalized_url
        )

        results.append(
            analyzed
        )

    results.sort(
        key=lambda item: (
            item.score,
            item.hostname,
        ),
        reverse=True,
    )

    return results


def _calculate_text_score(
    text_analysis,
) -> int:

    if text_analysis is None:
        return 0

    nlp_score = None

    if (
        text_analysis
        .nlp_analysis
        .status
        == "available"
    ):
        nlp_score = (
            text_analysis.nlp_score
        )

    return calculate_combined_text_risk(
        text_score=(
            text_analysis.text_score
        ),

        nlp_score=(
            nlp_score
        ),

        url_score=0,
    )


def _build_structure_evidence(
    *,
    inspection,
    parsed,
) -> list[
    FileEvidence
]:

    evidence = list(
        inspection.evidence
    )

    if (
        parsed.embedded_object_count
        > 0
    ):
        evidence.append(
            FileEvidence(
                code=(
                    "OOXML_EMBEDDED_OBJECT"
                ),

                category="package",

                title=(
                    "Обнаружены встроенные "
                    "объекты OOXML"
                ),

                description=(
                    "Документ содержит embedded/OLE "
                    "объекты. Они не исполнялись."
                ),

                score=35,

                severity="medium",
            )
        )

    if (
        parsed
        .external_non_http_relationship_count
        > 0
    ):
        evidence.append(
            FileEvidence(
                code=(
                    "OOXML_EXTERNAL_NON_HTTP_RELATIONSHIP"
                ),

                category="package",

                title=(
                    "Обнаружены внешние "
                    "связи OOXML"
                ),

                description=(
                    "Документ содержит external "
                    "relationship вне HTTP/HTTPS. "
                    "Внешний ресурс не открывался."
                ),

                score=30,

                severity="medium",
            )
        )

    if (
        parsed.document_type
        == "xlsx"
        and parsed.external_link_count
        > 0
    ):
        evidence.append(
            FileEvidence(
                code=(
                    "XLSX_EXTERNAL_LINKS"
                ),

                category="package",

                title=(
                    "Обнаружены внешние "
                    "ссылки книги Excel"
                ),

                description=(
                    "В OOXML-пакете присутствуют "
                    "externalLinks. Связанные "
                    "ресурсы не загружались."
                ),

                score=25,

                severity="medium",
            )
        )

    if (
        parsed.document_type
        == "xlsx"
        and parsed.hidden_sheet_count
        > 0
    ):
        evidence.append(
            FileEvidence(
                code=(
                    "XLSX_HIDDEN_SHEETS"
                ),

                category="package",

                title=(
                    "В книге есть скрытые листы"
                ),

                description=(
                    "Наличие скрытых листов само "
                    "по себе не является признаком "
                    "фишинга, но учитывается как "
                    "объяснимый структурный сигнал."
                ),

                score=5,

                severity="low",
            )
        )

    return evidence


def _determine_result(
    *,
    score: int,
    analysis_limited: bool,
    document_type: str,
) -> tuple[
    str,
    str,
    str,
]:

    label = (
        document_type.upper()
    )

    if score >= 60:
        return (
            "high",
            "HIGH_RISK",
            (
                f"{label}-документ содержит "
                "сильные признаки риска."
            ),
        )

    if score >= 25:
        return (
            "medium",
            "SUSPICIOUS",
            (
                f"В {label}-документе обнаружены "
                "подозрительные признаки."
            ),
        )

    if analysis_limited:
        return (
            "low",
            "NO_STRONG_RISK",
            (
                "Сильные признаки риска не "
                "обнаружены, однако Fast-анализ "
                "содержимого выполнялся "
                "с ограничениями."
            ),
        )

    return (
        "low",
        "NO_STRONG_RISK",
        (
            "Сильные признаки риска "
            "не обнаружены. Это не является "
            "гарантией безопасности документа."
        ),
    )


def analyze_ooxml(
    *,
    raw_file: bytes,
    filename: str | None,
) -> OoxmlAnalysisResult:
    """
    Полный безопасный Fast-анализ DOCX/XLSX.

    Использует:
    - File Inspector;
    - OOXML static parser;
    - существующий Document NLP / MiniLM;
    - существующий URL Analyzer;
    - общий File Risk Engine;
    - существующую Deep Recommendation Policy.

    Макросы, формулы и embedded objects
    не исполняются.
    """

    inspection = inspect_file(
        raw_file=raw_file,
        filename=filename,
    )

    if (
        inspection.detected_type
        not in {
            "docx",
            "xlsx",
        }
    ):
        raise ValueError(
            "Переданный файл не является "
            "DOCX или XLSX."
        )

    parsed = parse_ooxml_content(
        raw_file=raw_file,

        document_type=(
            inspection.detected_type
        ),
    )

    structural_evidence = (
        _build_structure_evidence(
            inspection=inspection,
            parsed=parsed,
        )
    )

    # inspection.static_score уже включает
    # extension mismatch / VBA.
    extra_structural_score = sum(
        item.score
        for item
        in structural_evidence
        if item.code
        not in {
            evidence.code
            for evidence
            in inspection.evidence
        }
    )

    structural_score = min(
        inspection.static_score
        + extra_structural_score,
        100,
    )

    (
        sampled_text,
        sampling_applied,
    ) = _sample_text(
        parsed.extracted_text
    )

    text_analysis = None

    if sampled_text:

        prepared_text = (
            _strip_urls(
                sampled_text
            )
            .strip()
        )

        if prepared_text:
            text_analysis = (
                analyze_document_text(
                    prepared_text
                )
            )

    text_score = (
        _calculate_text_score(
            text_analysis
        )
    )

    urls = _analyze_urls(
        parsed.urls
    )

    url_score = max(
        (
            item.score
            for item
            in urls
        ),
        default=0,
    )

    url_limit_applied = (
        len(
            parsed.urls
        )
        > MAX_OOXML_URLS_FOR_ANALYSIS
    )

    analysis_limited = (
        parsed.text_truncated
        or sampling_applied
        or url_limit_applied
    )

    final_score = (
        calculate_file_risk(
            structural_score=(
                structural_score
            ),

            text_score=(
                text_score
            ),

            url_score=(
                url_score
            ),
        )
    )

    (
        risk_level,
        verdict,
        summary,
    ) = _determine_result(
        score=final_score,

        analysis_limited=(
            analysis_limited
        ),

        document_type=(
            inspection.detected_type
        ),
    )

    text_heuristic_score = 0
    nlp_score = 0
    nlp_status = None
    nlp_probability = None

    if text_analysis is not None:

        text_heuristic_score = (
            text_analysis.text_score
        )

        nlp_score = (
            text_analysis.nlp_score
        )

        nlp_status = (
            text_analysis
            .nlp_analysis
            .status
        )

        nlp_probability = getattr(
            text_analysis.nlp_analysis,
            "phishing_probability",
            None,
        )

    deep_analysis = (
        calculate_deep_analysis_recommendation(
            final_score=(
                final_score
            ),

            risk_level=(
                risk_level
            ),

            analysis_limited=(
                analysis_limited
            ),

            structural_score=(
                structural_score
            ),

            text_score=(
                text_score
            ),

            url_score=(
                url_score
            ),

            text_heuristic_score=(
                text_heuristic_score
            ),

            nlp_score=(
                nlp_score
            ),

            nlp_status=(
                nlp_status
            ),

            nlp_phishing_probability=(
                nlp_probability
            ),

            # OOXML does not have PDF action
            # primitives. Strong macro risk is
            # already represented by
            # structural_score >= 60.
            has_javascript=False,
            has_open_action=False,
            has_additional_actions=False,
            has_launch_action=False,

            embedded_file_count=(
                parsed.embedded_object_count
            ),
        )
    )

    return OoxmlAnalysisResult(
        inspection=inspection,

        document_type=(
            inspection.detected_type
        ),

        extracted_text_length=(
            parsed.extracted_text_length
        ),

        text_truncated=(
            parsed.text_truncated
        ),

        has_extractable_text=(
            parsed.has_extractable_text
        ),

        analysis_limited=(
            analysis_limited
        ),

        external_relationship_count=(
            parsed.external_relationship_count
        ),

        external_non_http_relationship_count=(
            parsed
            .external_non_http_relationship_count
        ),

        embedded_object_count=(
            parsed.embedded_object_count
        ),

        hidden_sheet_count=(
            parsed.hidden_sheet_count
        ),

        external_link_count=(
            parsed.external_link_count
        ),

        structural_score=(
            structural_score
        ),

        text_score=(
            text_score
        ),

        url_score=(
            url_score
        ),

        score=(
            final_score
        ),

        risk_level=(
            risk_level
        ),

        verdict=(
            verdict
        ),

        summary=(
            summary
        ),

        structural_evidence=(
            structural_evidence
        ),

        text_analysis=(
            text_analysis
        ),

        urls=urls,

        url_count=len(
            urls
        ),

        deep_analysis=(
            deep_analysis
        ),

        analyzer_version=(
            "ooxml-analyzer-1.0"
        ),
    )
