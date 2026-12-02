from __future__ import annotations

import logging
import re
import time

from app.analyzers.file.document_text_analyzer import (
    analyze_document_text as analyze_text,
)
from app.analyzers.file.inspector import (
    inspect_file,
)
from app.analyzers.file.pdf_parser import (
    parse_pdf_content,
)
from app.analyzers.file.pdf_rules import (
    evaluate_pdf_structure,
)
from app.analyzers.file.pdf_schemas import (
    PdfAnalysisResult,
)
from app.analyzers.text.analyzer import (
    analyze_embedded_url,
)
from app.analyzers.url.normalizer import (
    UrlNormalizationError,
    normalize_url,
)
from app.services.deep_analysis_recommendation_service import (
    DeepAnalysisRecommendation,
    calculate_deep_analysis_recommendation,
)
from app.services.file_risk_engine import (
    calculate_file_risk,
)
from app.services.text_risk_engine import (
    calculate_combined_text_risk,
)


logger = logging.getLogger(
    "uvicorn.error"
)


# =========================================================
# PERFORMANCE LIMITS
# =========================================================

MAX_PDF_TEXT_FOR_NLP_CHARS = 3500

MAX_PDF_URLS_FOR_ANALYSIS = 12


HTTP_URL_PATTERN = re.compile(
    r"https?://[^\s<>\"'\]\[()]+",
    flags=re.IGNORECASE,
)


def sample_pdf_text_for_analysis(
    text: str,
) -> tuple[
    str,
    bool,
]:
    """
    Для длинного PDF берём выборку:

    - начало;
    - середину;
    - конец.

    Полный текст не отправляется
    в Document NLP.
    """

    prepared = (
        text
        or ""
    ).strip()

    if (
        len(prepared)
        <= MAX_PDF_TEXT_FOR_NLP_CHARS
    ):
        return (
            prepared,
            False,
        )

    separator = "\n\n"

    available = (
        MAX_PDF_TEXT_FOR_NLP_CHARS
        - len(separator) * 2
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
            len(prepared)
            // 2
        )
        - (
            middle_size
            // 2
        ),
        0,
    )

    first_part = prepared[
        :first_size
    ]

    middle_part = prepared[
        middle_start:
        middle_start + middle_size
    ]

    last_part = prepared[
        -last_size:
    ]

    sampled = separator.join(
        (
            first_part,
            middle_part,
            last_part,
        )
    )

    return (
        sampled,
        True,
    )


def extract_http_urls_from_text(
    text: str,
) -> list[str]:
    """
    Быстро извлекает HTTP/HTTPS URL
    без запуска URL Analyzer.
    """

    if not text:
        return []

    results: list[str] = []

    seen: set[str] = set()

    for match in HTTP_URL_PATTERN.finditer(
        text
    ):
        url = (
            match
            .group(0)
            .rstrip(
                ".,;:!?"
            )
        )

        if (
            not url
            or url in seen
        ):
            continue

        seen.add(
            url
        )

        results.append(
            url
        )

    return results


def strip_http_urls_from_text(
    text: str,
) -> str:
    """
    Убирает URL перед анализом текста PDF.

    URL обрабатываются отдельно
    основным URL Analyzer.
    """

    return HTTP_URL_PATTERN.sub(
        " [URL] ",
        text,
    )


def select_pdf_url_candidates(
    *,
    annotation_urls: list[str],
    text_urls: list[str],
) -> tuple[
    list[str],
    bool,
]:
    """
    Формирует ограниченный список URL.

    Сначала анализируем кликабельные
    PDF-аннотации, затем URL,
    найденные в тексте.
    """

    selected: list[str] = []

    seen: set[str] = set()

    all_candidates = [
        *annotation_urls,
        *text_urls,
    ]

    for raw_url in all_candidates:

        prepared = (
            raw_url
            or ""
        ).strip()

        if (
            not prepared
            or prepared in seen
        ):
            continue

        seen.add(
            prepared
        )

        if (
            len(selected)
            >= MAX_PDF_URLS_FOR_ANALYSIS
        ):
            break

        selected.append(
            prepared
        )

    unique_count = len(
        {
            item.strip()
            for item in all_candidates
            if item
            and item.strip()
        }
    )

    was_limited = (
        unique_count
        > MAX_PDF_URLS_FOR_ANALYSIS
    )

    return (
        selected,
        was_limited,
    )


def calculate_pdf_text_score(
    text_analysis,
) -> int:
    """
    Использует:

    - text heuristics;
    - Document NLP / MiniLM.

    URL-компонент здесь равен 0,
    потому что URL PDF считаются отдельно.
    """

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

        nlp_score=nlp_score,

        url_score=0,
    )


def analyze_pdf_urls(
    raw_urls: list[str],
):
    """
    Выполняет URL-анализ
    только для ограниченного списка.
    """

    results = []

    normalized_seen: set[str] = set()

    for raw_url in raw_urls:

        try:
            normalized = normalize_url(
                raw_url
            )

        except UrlNormalizationError:
            continue

        normalized_key = (
            normalized.normalized_url
        )

        if (
            normalized_key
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


def determine_pdf_result(
    *,
    score: int,
    analysis_limited: bool,
) -> tuple[
    str,
    str,
    str,
]:

    if score >= 60:
        return (
            "high",
            "HIGH_RISK",
            (
                "Документ содержит сильные "
                "признаки риска. Не открывайте "
                "ссылки и встроенные объекты "
                "без дополнительной проверки."
            ),
        )

    if score >= 25:
        return (
            "medium",
            "SUSPICIOUS",
            (
                "В PDF обнаружены подозрительные "
                "признаки. Документ требует "
                "дополнительной проверки."
            ),
        )

    if analysis_limited:
        return (
            "low",
            "NO_STRONG_RISK",
            (
                "Сильные признаки риска не "
                "обнаружены, однако применялись "
                "ограничения анализа содержимого. "
                "Результат не является гарантией "
                "безопасности документа."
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


def build_pdf_deep_analysis_recommendation(
    *,
    final_score: int,
    risk_level: str,
    analysis_limited: bool,

    structural_score: int,
    text_score: int,
    url_score: int,

    text_analysis,

    has_javascript: bool,
    has_open_action: bool,
    has_additional_actions: bool,
    has_launch_action: bool,
    embedded_file_count: int,
) -> DeepAnalysisRecommendation:
    """
    Соединяет PDF Fast Analysis
    с Deep Recommendation Service.

    Никакой Deep-анализ здесь
    ещё не запускается.
    """

    text_heuristic_score = 0

    nlp_score = 0

    nlp_status = None

    nlp_phishing_probability = None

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

        nlp_phishing_probability = (
            text_analysis
            .nlp_analysis
            .phishing_probability
        )

    return (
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
                nlp_phishing_probability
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
        )
    )


def analyze_pdf(
    *,
    raw_pdf: bytes,
    filename: str | None,
) -> PdfAnalysisResult:
    """
    Полный статический анализ PDF.

    Fast Document NLP:
    MiniLM.

    Deep Analysis:
    пока только рекомендация.
    """

    total_started = (
        time.perf_counter()
    )

    # =====================================================
    # FILE INSPECTOR
    # =====================================================

    phase_started = (
        time.perf_counter()
    )

    inspection = inspect_file(
        raw_file=raw_pdf,
        filename=filename,
    )

    if (
        inspection.detected_type
        != "pdf"
    ):
        raise ValueError(
            "Переданный файл "
            "не является PDF."
        )

    inspector_seconds = (
        time.perf_counter()
        - phase_started
    )

    # =====================================================
    # PDF PARSER
    # =====================================================

    phase_started = (
        time.perf_counter()
    )

    parsed = parse_pdf_content(
        raw_pdf
    )

    parser_seconds = (
        time.perf_counter()
        - phase_started
    )

    # =====================================================
    # STRUCTURE
    # =====================================================

    structural_evidence = (
        evaluate_pdf_structure(
            parsed
        )
    )

    structural_score = min(
        (
            inspection.static_score
            + sum(
                item.score
                for item
                in structural_evidence
            )
        ),
        100,
    )

    # =====================================================
    # TEXT
    # =====================================================

    phase_started = (
        time.perf_counter()
    )

    (
        sampled_text,
        text_sampling_applied,
    ) = sample_pdf_text_for_analysis(
        parsed.extracted_text
    )

    text_analysis = None

    if sampled_text:

        text_without_urls = (
            strip_http_urls_from_text(
                sampled_text
            )
        )

        text_without_urls = (
            text_without_urls.strip()
        )

        if text_without_urls:
            text_analysis = analyze_text(
                text_without_urls
            )

    text_score = (
        calculate_pdf_text_score(
            text_analysis
        )
    )

    text_seconds = (
        time.perf_counter()
        - phase_started
    )

    # =====================================================
    # URL
    # =====================================================

    phase_started = (
        time.perf_counter()
    )

    text_urls = (
        extract_http_urls_from_text(
            parsed.extracted_text
        )
    )

    (
        selected_urls,
        url_limit_applied,
    ) = select_pdf_url_candidates(
        annotation_urls=(
            parsed.annotation_urls
        ),

        text_urls=text_urls,
    )

    urls = analyze_pdf_urls(
        selected_urls
    )

    url_score = max(
        (
            item.score
            for item
            in urls
        ),
        default=0,
    )

    url_seconds = (
        time.perf_counter()
        - phase_started
    )

    # =====================================================
    # FINAL RISK
    # =====================================================

    analysis_limited = (
        not parsed.has_extractable_text
        or parsed.text_truncated
        or (
            parsed
            .text_extraction_error_count
            > 0
        )
        or text_sampling_applied
        or url_limit_applied
    )

    final_score = calculate_file_risk(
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

    (
        risk_level,
        verdict,
        summary,
    ) = determine_pdf_result(
        score=final_score,
        analysis_limited=(
            analysis_limited
        ),
    )

    # =====================================================
    # DEEP ANALYSIS RECOMMENDATION
    #
    # ВАЖНО:
    # это НЕ меняет final_score.
    # Это только рекомендация.
    # =====================================================

    deep_analysis = (
        build_pdf_deep_analysis_recommendation(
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

            text_analysis=(
                text_analysis
            ),

            has_javascript=(
                parsed.has_javascript
            ),

            has_open_action=(
                parsed.has_open_action
            ),

            has_additional_actions=(
                parsed.has_additional_actions
            ),

            has_launch_action=(
                parsed.has_launch_action
            ),

            embedded_file_count=(
                parsed.embedded_file_count
            ),
        )
    )

    total_seconds = (
        time.perf_counter()
        - total_started
    )

    logger.info(
        (
            "PDF analysis completed: "
            "total=%.2fs "
            "inspector=%.2fs "
            "parser=%.2fs "
            "text=%.2fs "
            "urls=%.2fs "
            "pages=%d "
            "analyzed_urls=%d "
            "limited=%s "
            "deep=%s"
        ),
        total_seconds,
        inspector_seconds,
        parser_seconds,
        text_seconds,
        url_seconds,
        parsed.page_count,
        len(urls),
        analysis_limited,
        deep_analysis.level,
    )

    return PdfAnalysisResult(
        inspection=inspection,

        page_count=(
            parsed.page_count
        ),

        extracted_text_length=(
            parsed.extracted_text_length
        ),

        text_truncated=(
            parsed.text_truncated
        ),

        pages_with_text=(
            parsed.pages_with_text
        ),

        text_extraction_error_count=(
            parsed
            .text_extraction_error_count
        ),

        has_extractable_text=(
            parsed.has_extractable_text
        ),

        analysis_limited=(
            analysis_limited
        ),

        has_javascript=(
            parsed.has_javascript
        ),

        has_open_action=(
            parsed.has_open_action
        ),

        has_additional_actions=(
            parsed.has_additional_actions
        ),

        has_launch_action=(
            parsed.has_launch_action
        ),

        embedded_file_count=(
            parsed.embedded_file_count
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
            "pdf-analyzer-1.1"
        ),
    )