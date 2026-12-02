from __future__ import annotations

import re

from hashlib import sha256

from app.analyzers.file.document_nlp_service import (
    analyze_document_with_nlp,
)
from app.analyzers.text.rules import (
    evaluate_text_rules,
    normalize_text,
)
from app.analyzers.text.schemas import (
    TextAnalysisResult,
    TextVerdict,
)
from app.services.text_risk_engine import (
    calculate_combined_text_risk,
)


MAX_DOCUMENT_TEXT_LENGTH = 20_000


def count_document_words(
    text: str,
) -> int:
    return len(
        re.findall(
            r"\b[\w-]+\b",
            text,
            flags=re.UNICODE,
        )
    )


def determine_document_text_verdict(
    score: int,
) -> tuple[
    str,
    TextVerdict,
    str,
]:
    if score >= 60:
        return (
            "high",
            TextVerdict.PHISHING,
            (
                "Текст документа содержит "
                "сильные признаки социальной "
                "инженерии или семантического "
                "фишинга."
            ),
        )

    if score >= 25:
        return (
            "medium",
            TextVerdict.SUSPICIOUS,
            (
                "В тексте документа обнаружены "
                "подозрительные признаки."
            ),
        )

    return (
        "low",
        TextVerdict.LEGITIMATE,
        (
            "Сильные признаки риска "
            "в тексте документа "
            "не обнаружены."
        ),
    )


def analyze_document_text(
    raw_text: str,
) -> TextAnalysisResult:
    """
    Анализирует ТОЛЬКО текстовую
    составляющую документа.

    Использует:
    - существующие text heuristics;
    - отдельный Document NLP / MiniLM.

    URL здесь НЕ анализируются,
    потому что PDF Analyzer
    обрабатывает их отдельно.
    """

    prepared_text = normalize_text(
        str(
            raw_text
            or ""
        )
    )

    if not prepared_text:
        raise ValueError(
            "Текст документа пуст."
        )

    if (
        len(prepared_text)
        > MAX_DOCUMENT_TEXT_LENGTH
    ):
        prepared_text = (
            prepared_text[
                :MAX_DOCUMENT_TEXT_LENGTH
            ]
        )

    # =====================================================
    # 1. СТАРЫЕ ЭВРИСТИКИ TEXT ANALYZER
    # =====================================================

    evidence = evaluate_text_rules(
        prepared_text
    )

    text_score = min(
        sum(
            item.score
            for item in evidence
        ),
        100,
    )

    # =====================================================
    # 2. DOCUMENT NLP = MINILM
    # =====================================================

    nlp_analysis = (
        analyze_document_with_nlp(
            prepared_text
        )
    )

    nlp_score = (
        nlp_analysis.risk_score
        if (
            nlp_analysis.status
            == "available"
            and nlp_analysis.risk_score
            is not None
        )
        else 0
    )

    nlp_score_for_engine = (
        nlp_score
        if (
            nlp_analysis.status
            == "available"
        )
        else None
    )

    # =====================================================
    # 3. URL ЗДЕСЬ НЕТ
    # =====================================================
    #
    # URL PDF анализируются отдельно
    # основным URL Analyzer.
    # =====================================================

    url_score = 0

    # =====================================================
    # 4. TEXT COMPONENT RISK
    # =====================================================

    final_score = (
        calculate_combined_text_risk(
            text_score=text_score,
            nlp_score=(
                nlp_score_for_engine
            ),
            url_score=url_score,
        )
    )

    (
        risk_level,
        verdict,
        summary,
    ) = (
        determine_document_text_verdict(
            final_score
        )
    )

    text_hash = sha256(
        prepared_text.encode(
            "utf-8"
        )
    ).hexdigest()

    return TextAnalysisResult(
        analysis_id=None,

        text_sha256=(
            text_hash
        ),

        text_length=len(
            prepared_text
        ),

        word_count=(
            count_document_words(
                prepared_text
            )
        ),

        extracted_url_count=0,

        has_urls=False,

        text_score=(
            text_score
        ),

        nlp_score=(
            nlp_score
        ),

        url_score=0,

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

        evidence=(
            evidence
        ),

        nlp_analysis=(
            nlp_analysis
        ),

        urls=[],

        analyzer_version=(
            "document-text-fast-nlp-1.0"
        ),
    )