# from __future__ import annotations

# import re

# from hashlib import sha256

# from app.analyzers.text.rules import (
#     evaluate_text_rules,
#     normalize_text,
# )
# from app.analyzers.text.schemas import (
#     EmbeddedUrlAnalysis,
#     TextAnalysisResult,
#     TextVerdict,
# )
# from app.analyzers.text.url_extractor import (
#     extract_urls_from_text,
# )
# from app.analyzers.url.analyzer import (
#     analyze_url,
# )
# from app.services.text_risk_engine import (
#     calculate_combined_text_risk,
# )


# MAX_TEXT_LENGTH = 20_000


# class TextAnalysisError(ValueError):
#     """
#     Ошибка пользовательского ввода текста.
#     """


# def count_words(
#     text: str,
# ) -> int:
#     """
#     Подсчитывает слова и числовые токены.
#     """

#     return len(
#         re.findall(
#             r"\b[\w-]+\b",
#             text,
#             flags=re.UNICODE,
#         )
#     )


# def determine_text_verdict(
#     score: int,
# ) -> tuple[
#     str,
#     TextVerdict,
#     str,
# ]:
#     """
#     Определяет уровень риска
#     и итоговое пояснение.
#     """

#     if score >= 60:
#         return (
#             "high",
#             TextVerdict.PHISHING,
#             (
#                 "Сообщение содержит серьёзные "
#                 "признаки социальной инженерии "
#                 "или опасные URL. Не выполняйте "
#                 "указанные действия без независимой "
#                 "проверки отправителя."
#             ),
#         )

#     if score >= 25:
#         return (
#             "medium",
#             TextVerdict.SUSPICIOUS,
#             (
#                 "В сообщении обнаружены "
#                 "подозрительные приёмы воздействия. "
#                 "Проверьте отправителя и запрос "
#                 "по независимому каналу связи."
#             ),
#         )

#     return (
#         "low",
#         TextVerdict.LEGITIMATE,
#         (
#             "Явные признаки фишинговой манипуляции "
#             "не обнаружены. Это не является "
#             "гарантией безопасности сообщения."
#         ),
#     )


# def analyze_embedded_url(
#     raw_url: str,
# ) -> EmbeddedUrlAnalysis:
#     """
#     Выполняет URL-анализ и возвращает
#     компактный результат для Text Analyzer.

#     Отдельная запись в URL-истории
#     на этом этапе не создаётся.
#     """

#     result = analyze_url(
#         raw_url
#     )

#     return EmbeddedUrlAnalysis(
#         input_url=raw_url,
#         normalized_url=(
#             result
#             .normalized
#             .normalized_url
#         ),
#         hostname=(
#             result.normalized.hostname
#         ),
#         registered_domain=(
#             result
#             .normalized
#             .registered_domain
#         ),
#         score=result.score,
#         risk_level=result.risk_level,
#         verdict=result.verdict.value,
#         summary=result.summary,
#         ml_probability_percent=(
#             result
#             .ml_analysis
#             .probability_percent
#         ),
#         threat_intelligence_matched=(
#             result
#             .threat_intelligence
#             .matched
#         ),
#         evidence_codes=[
#             item.code
#             for item in result.evidence
#         ],
#     )


# def analyze_text(
#     raw_text: str,
# ) -> TextAnalysisResult:
#     """
#     Выполняет анализ сообщения:

#     - нормализация;
#     - правила социальной инженерии;
#     - извлечение URL;
#     - проверка URL существующим анализатором;
#     - объединение компонентов риска.
#     """

#     if raw_text is None:
#         raise TextAnalysisError(
#             "Текст сообщения не был передан."
#         )

#     prepared_text = normalize_text(
#         str(raw_text)
#     )

#     if not prepared_text:
#         raise TextAnalysisError(
#             "Введите текст сообщения."
#         )

#     if len(prepared_text) > MAX_TEXT_LENGTH:
#         raise TextAnalysisError(
#             "Текст слишком длинный. "
#             f"Допустимо не более "
#             f"{MAX_TEXT_LENGTH} символов."
#         )

#     evidence = evaluate_text_rules(
#         prepared_text
#     )

#     text_score = min(
#         sum(
#             item.score
#             for item in evidence
#         ),
#         100,
#     )

#     extracted_urls = (
#         extract_urls_from_text(
#             prepared_text
#         )
#     )

#     analyzed_urls = [
#         analyze_embedded_url(
#             raw_url
#         )
#         for raw_url in extracted_urls
#     ]

#     url_score = max(
#         (
#             item.score
#             for item in analyzed_urls
#         ),
#         default=0,
#     )

#     final_score = (
#         calculate_combined_text_risk(
#             text_score=text_score,
#             url_score=url_score,
#         )
#     )

#     (
#         risk_level,
#         verdict,
#         summary,
#     ) = determine_text_verdict(
#         final_score
#     )

#     text_hash = sha256(
#         prepared_text.encode(
#             "utf-8"
#         )
#     ).hexdigest()

#     return TextAnalysisResult(
#         text_sha256=text_hash,
#         text_length=len(
#             prepared_text
#         ),
#         word_count=count_words(
#             prepared_text
#         ),
#         extracted_url_count=len(
#             analyzed_urls
#         ),
#         text_score=text_score,
#         url_score=url_score,
#         score=final_score,
#         risk_level=risk_level,
#         verdict=verdict,
#         summary=summary,
#         evidence=evidence,
#         urls=analyzed_urls,
#         analyzer_version=(
#             "text-rules-url-1.0"
#         ),
#     )

from __future__ import annotations

import re

from hashlib import sha256

from app.analyzers.text.nlp_service import (
    analyze_text_with_nlp,
)
from app.analyzers.text.rules import (
    evaluate_text_rules,
    normalize_text,
)
from app.analyzers.text.schemas import (
    EmbeddedUrlAnalysis,
    TextAnalysisResult,
    TextVerdict,
)
from app.analyzers.text.url_extractor import (
    extract_urls_from_text,
)
from app.analyzers.url.analyzer import (
    analyze_url,
)
from app.services.text_risk_engine import (
    calculate_combined_text_risk,
)


MAX_TEXT_LENGTH = 20_000


class TextAnalysisError(ValueError):
    pass


def count_words(
    text: str,
) -> int:
    return len(
        re.findall(
            r"\b[\w-]+\b",
            text,
            flags=re.UNICODE,
        )
    )


def determine_text_verdict(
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
                "Сообщение содержит серьёзные "
                "признаки социальной инженерии, "
                "семантического фишинга или "
                "опасные URL. Требуется "
                "независимая проверка отправителя."
            ),
        )

    if score >= 25:
        return (
            "medium",
            TextVerdict.SUSPICIOUS,
            (
                "В сообщении обнаружены "
                "подозрительные признаки. "
                "Проверьте запрос и отправителя "
                "по независимому каналу связи."
            ),
        )

    return (
        "low",
        TextVerdict.LEGITIMATE,
        (
            "Явные признаки фишинговой "
            "манипуляции не обнаружены. "
            "Это не является гарантией "
            "безопасности сообщения."
        ),
    )


def analyze_embedded_url(
    raw_url: str,
) -> EmbeddedUrlAnalysis:
    """
    Здесь используется именно наш
    основной URL Analyzer.
    """

    result = analyze_url(
        raw_url
    )

    return EmbeddedUrlAnalysis(
        input_url=raw_url,
        normalized_url=(
            result.normalized.normalized_url
        ),
        hostname=(
            result.normalized.hostname
        ),
        registered_domain=(
            result.normalized.registered_domain
        ),
        score=result.score,
        risk_level=result.risk_level,
        verdict=result.verdict.value,
        summary=result.summary,
        ml_probability_percent=(
            result
            .ml_analysis
            .probability_percent
        ),
        threat_intelligence_matched=(
            result
            .threat_intelligence
            .matched
        ),
        evidence_codes=[
            item.code
            for item in result.evidence
        ],
    )


def analyze_text(
    raw_text: str,
) -> TextAnalysisResult:
    if raw_text is None:
        raise TextAnalysisError(
            "Текст сообщения не был передан."
        )

    prepared_text = normalize_text(
        str(raw_text)
    )

    if not prepared_text:
        raise TextAnalysisError(
            "Введите текст сообщения."
        )

    if len(prepared_text) > MAX_TEXT_LENGTH:
        raise TextAnalysisError(
            "Текст слишком длинный. "
            f"Допустимо не более "
            f"{MAX_TEXT_LENGTH} символов."
        )

    # 1. Объяснимые правила.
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

    # 2. NLP.
    nlp_analysis = (
        analyze_text_with_nlp(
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
        if nlp_analysis.status
        == "available"
        else None
    )

    # 3. URL.
    extracted_urls = (
        extract_urls_from_text(
            prepared_text
        )
    )

    analyzed_urls = [
        analyze_embedded_url(
            raw_url
        )
        for raw_url in extracted_urls
    ]

    url_score = max(
        (
            item.score
            for item in analyzed_urls
        ),
        default=0,
    )

    # 4. Общий риск.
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
    ) = determine_text_verdict(
        final_score
    )

    text_hash = sha256(
        prepared_text.encode(
            "utf-8"
        )
    ).hexdigest()

    return TextAnalysisResult(
        analysis_id=None,
        text_sha256=text_hash,
        text_length=len(
            prepared_text
        ),
        word_count=count_words(
            prepared_text
        ),
        extracted_url_count=len(
            analyzed_urls
        ),
        has_urls=bool(
            analyzed_urls
        ),
        text_score=text_score,
        nlp_score=nlp_score,
        url_score=url_score,
        score=final_score,
        risk_level=risk_level,
        verdict=verdict,
        summary=summary,
        evidence=evidence,
        nlp_analysis=nlp_analysis,
        urls=analyzed_urls,
        analyzer_version=(
            "text-rules-nlp-url-2.0"
        ),
    )