# # # from app.analyzers.url.heuristics import (
# # #     evaluate_url_heuristics,
# # # )
# # # from app.analyzers.url.normalizer import (
# # #     normalize_url,
# # # )
# # # from app.analyzers.url.schemas import (
# # #     UrlAnalysisResult,
# # #     Verdict,
# # # )


# # # def analyze_url(raw_url: str) -> UrlAnalysisResult:
# # #     """
# # #     Выполняет первый уровень анализа URL.

# # #     Текущая версия использует только нормализацию
# # #     и эвристические правила.

# # #     Позже сюда будут добавлены:
# # #     - машинная модель;
# # #     - whitelist и blacklist;
# # #     - Threat Intelligence;
# # #     - DNS и TLS;
# # #     - безопасное раскрытие редиректов.
# # #     """

# # #     normalized = normalize_url(raw_url)

# # #     evidence = evaluate_url_heuristics(
# # #         normalized
# # #     )

# # #     score = min(
# # #         sum(item.score for item in evidence),
# # #         100,
# # #     )

# # #     if score >= 60:
# # #         risk_level = "high"
# # #         verdict = Verdict.PHISHING

# # #         summary = (
# # #             "Обнаружено несколько серьёзных признаков риска. "
# # #             "Не открывайте ссылку и не вводите данные."
# # #         )

# # #     elif score >= 25:
# # #         risk_level = "medium"
# # #         verdict = Verdict.SUSPICIOUS

# # #         summary = (
# # #             "Ссылка содержит подозрительные признаки. "
# # #             "Перед использованием требуется дополнительная проверка."
# # #         )

# # #     else:
# # #         risk_level = "low"
# # #         verdict = Verdict.LEGITIMATE

# # #         summary = (
# # #             "Явные эвристические признаки фишинга не обнаружены. "
# # #             "Это не является гарантией безопасности ссылки."
# # #         )

# # #     return UrlAnalysisResult(
# # #         input_url=raw_url,
# # #         normalized=normalized,
# # #         score=score,
# # #         risk_level=risk_level,
# # #         verdict=verdict,
# # #         summary=summary,
# # #         evidence=evidence,
# # #     )

# # from app.analyzers.url.brand_similarity import (
# #     evaluate_brand_similarity,
# # )
# # from app.analyzers.url.heuristics import (
# #     evaluate_url_heuristics,
# # )
# # from app.analyzers.url.normalizer import (
# #     normalize_url,
# # )
# # from app.analyzers.url.schemas import (
# #     UrlAnalysisResult,
# #     Verdict,
# # )


# # def analyze_url(
# #     raw_url: str,
# # ) -> UrlAnalysisResult:
# #     """
# #     Выполняет эвристический анализ URL.

# #     Текущая версия использует:
# #     - нормализацию;
# #     - структурные эвристики;
# #     - поиск имитации известных брендов.

# #     Позже будут добавлены:
# #     - whitelist и blacklist;
# #     - машинное обучение;
# #     - Threat Intelligence;
# #     - DNS и TLS;
# #     - безопасное раскрытие редиректов.
# #     """

# #     normalized = normalize_url(
# #         raw_url
# #     )

# #     structural_evidence = (
# #         evaluate_url_heuristics(
# #             normalized
# #         )
# #     )

# #     brand_evidence = (
# #         evaluate_brand_similarity(
# #             normalized
# #         )
# #     )

# #     evidence = [
# #         *structural_evidence,
# #         *brand_evidence,
# #     ]

# #     # На сайте сначала показываются
# #     # наиболее серьёзные признаки.
# #     evidence.sort(
# #         key=lambda item: item.score,
# #         reverse=True,
# #     )

# #     score = min(
# #         sum(
# #             item.score
# #             for item in evidence
# #         ),
# #         100,
# #     )

# #     if score >= 60:
# #         risk_level = "high"
# #         verdict = Verdict.PHISHING

# #         summary = (
# #             "Обнаружено несколько серьёзных "
# #             "признаков риска. Не открывайте "
# #             "ссылку и не вводите данные."
# #         )

# #     elif score >= 25:
# #         risk_level = "medium"
# #         verdict = Verdict.SUSPICIOUS

# #         summary = (
# #             "Ссылка содержит подозрительные "
# #             "признаки. Перед использованием "
# #             "требуется дополнительная проверка."
# #         )

# #     else:
# #         risk_level = "low"
# #         verdict = Verdict.LEGITIMATE

# #         summary = (
# #             "Явные эвристические признаки "
# #             "фишинга не обнаружены. Это не "
# #             "является гарантией безопасности."
# #         )

# #     return UrlAnalysisResult(
# #         input_url=raw_url,
# #         normalized=normalized,
# #         score=score,
# #         risk_level=risk_level,
# #         verdict=verdict,
# #         summary=summary,
# #         evidence=evidence,
# #         analyzer_version=(
# #             "url-heuristics-brands-1.1"
# #         ),
# #     )

# from app.analyzers.url.brand_similarity import (
#     evaluate_brand_similarity,
# )
# from app.analyzers.url.heuristics import (
#     evaluate_url_heuristics,
# )
# from app.analyzers.url.normalizer import (
#     normalize_url,
# )
# from app.analyzers.url.schemas import (
#     TrustSignal,
#     UrlAnalysisResult,
#     Verdict,
# )
# from app.analyzers.url.trust_lists import (
#     find_trust_match,
# )


# HIGH_SEVERITY_TRUST_CAP = -5


# def calculate_trust_signal(
#     *,
#     score_before_trust: int,
#     has_high_severity_evidence: bool,
#     normalized_url,
# ) -> TrustSignal | None:
#     """
#     Находит whitelist-совпадение
#     и рассчитывает безопасную корректировку.

#     При серьёзных признаках whitelist может
#     уменьшить риск максимум на 5 баллов.
#     """

#     trust_match = find_trust_match(
#         normalized_url
#     )

#     if trust_match is None:
#         return None

#     policy_adjustment = (
#         trust_match.suggested_adjustment
#     )

#     if has_high_severity_evidence:
#         policy_adjustment = max(
#             policy_adjustment,
#             HIGH_SEVERITY_TRUST_CAP,
#         )

#     # Не позволяем риску стать отрицательным.
#     applied_adjustment = max(
#         policy_adjustment,
#         -score_before_trust,
#     )

#     return TrustSignal(
#         code=trust_match.code,
#         title=trust_match.title,
#         description=trust_match.description,
#         level=trust_match.level,
#         source=trust_match.source,
#         base_adjustment=(
#             trust_match.suggested_adjustment
#         ),
#         applied_adjustment=(
#             applied_adjustment
#         ),
#     )


# def determine_verdict(
#     score: int,
# ) -> tuple[str, Verdict, str]:
#     """
#     Преобразует итоговый балл
#     в уровень риска и вердикт.
#     """

#     if score >= 60:
#         return (
#             "high",
#             Verdict.PHISHING,
#             (
#                 "Обнаружено несколько серьёзных "
#                 "признаков риска. Не открывайте "
#                 "ссылку и не вводите данные."
#             ),
#         )

#     if score >= 25:
#         return (
#             "medium",
#             Verdict.SUSPICIOUS,
#             (
#                 "Ссылка содержит подозрительные "
#                 "признаки. Перед использованием "
#                 "требуется дополнительная проверка."
#             ),
#         )

#     return (
#         "low",
#         Verdict.LEGITIMATE,
#         (
#             "Явные признаки высокого риска "
#             "не обнаружены. Это не является "
#             "гарантией безопасности."
#         ),
#     )


# def analyze_url(
#     raw_url: str,
# ) -> UrlAnalysisResult:
#     """
#     Выполняет анализ URL.

#     Текущая версия использует:
#     - нормализацию;
#     - структурные эвристики;
#     - поиск имитации брендов;
#     - публичный и корпоративный whitelist.
#     """

#     normalized = normalize_url(
#         raw_url
#     )

#     structural_evidence = (
#         evaluate_url_heuristics(
#             normalized
#         )
#     )

#     brand_evidence = (
#         evaluate_brand_similarity(
#             normalized
#         )
#     )

#     evidence = [
#         *structural_evidence,
#         *brand_evidence,
#     ]

#     evidence.sort(
#         key=lambda item: item.score,
#         reverse=True,
#     )

#     score_before_trust = min(
#         sum(
#             item.score
#             for item in evidence
#         ),
#         100,
#     )

#     has_high_severity_evidence = any(
#         item.severity == "high"
#         for item in evidence
#     )

#     trust_signal = calculate_trust_signal(
#         score_before_trust=(
#             score_before_trust
#         ),
#         has_high_severity_evidence=(
#             has_high_severity_evidence
#         ),
#         normalized_url=normalized,
#     )

#     trust_signals: list[TrustSignal] = []

#     if trust_signal is not None:
#         trust_signals.append(
#             trust_signal
#         )

#     trust_adjustment = sum(
#         item.applied_adjustment
#         for item in trust_signals
#     )

#     final_score = max(
#         0,
#         min(
#             score_before_trust
#             + trust_adjustment,
#             100,
#         ),
#     )

#     (
#         risk_level,
#         verdict,
#         summary,
#     ) = determine_verdict(
#         final_score
#     )

#     return UrlAnalysisResult(
#         input_url=raw_url,
#         normalized=normalized,
#         score_before_trust=(
#             score_before_trust
#         ),
#         trust_adjustment=(
#             trust_adjustment
#         ),
#         score=final_score,
#         risk_level=risk_level,
#         verdict=verdict,
#         summary=summary,
#         evidence=evidence,
#         trust_signals=trust_signals,
#         analyzer_version=(
#             "url-heuristics-brands-whitelist-1.2"
#         ),
#     )

from app.analyzers.url.domain_impersonation import (
    evaluate_domain_impersonation,
)
from app.analyzers.url.heuristics import (
    evaluate_url_heuristics,
)
from app.analyzers.url.normalizer import (
    normalize_url,
)
from app.analyzers.url.schemas import (
    TrustSignal,
    UrlAnalysisResult,
    Verdict,
)
from app.analyzers.url.trust_lists import (
    find_trust_match,
)
from app.analyzers.url.ml_service import (
    analyze_url_with_ml,
)
from app.services.risk_engine import (
    calculate_combined_url_risk,
)

from app.analyzers.url.threat_intelligence import (
    analyze_url_with_threat_intelligence,
)

HIGH_SEVERITY_TRUST_CAP = -5


def calculate_trust_signal(
    *,
    score_before_trust: int,
    has_high_severity_evidence: bool,
    normalized_url,
) -> TrustSignal | None:
    """
    Применяет доверие только
    при точном совпадении.
    """

    trust_match = find_trust_match(
        normalized_url
    )

    if trust_match is None:
        return None

    policy_adjustment = (
        trust_match.suggested_adjustment
    )

    if has_high_severity_evidence:
        policy_adjustment = max(
            policy_adjustment,
            HIGH_SEVERITY_TRUST_CAP,
        )

    applied_adjustment = max(
        policy_adjustment,
        -score_before_trust,
    )

    return TrustSignal(
        code=trust_match.code,
        title=trust_match.title,
        description=trust_match.description,
        level=trust_match.level,
        source=trust_match.source,
        base_adjustment=(
            trust_match.suggested_adjustment
        ),
        applied_adjustment=(
            applied_adjustment
        ),
    )


def determine_verdict(
    score: int,
) -> tuple[str, Verdict, str]:
    if score >= 60:
        return (
            "high",
            Verdict.PHISHING,
            (
                "Обнаружено несколько серьёзных "
                "признаков риска. Не открывайте "
                "ссылку и не вводите данные."
            ),
        )

    if score >= 25:
        return (
            "medium",
            Verdict.SUSPICIOUS,
            (
                "Ссылка содержит подозрительные "
                "признаки. Перед использованием "
                "требуется дополнительная проверка."
            ),
        )

    return (
        "low",
        Verdict.LEGITIMATE,
        (
            "Явные признаки высокого риска "
            "не обнаружены. Это не является "
            "гарантией безопасности."
        ),
    )


def remove_duplicate_identity_signals(
    *,
    structural_evidence,
    impersonation_evidence,
):
    """
    Не начисляет дважды баллы
    за один и тот же способ подмены.
    """

    if not impersonation_evidence:
        return structural_evidence

    impersonation_code = (
        impersonation_evidence[0].code
    )

    excluded_codes: set[str] = set()

    if impersonation_code.endswith(
        "_HOMOGLYPH"
    ):
        excluded_codes.update(
            {
                "URL_MIXED_SCRIPTS",
                "URL_INTERNATIONALIZED_DOMAIN",
            }
        )

    if impersonation_code.endswith(
        "_LEETSPEAK"
    ):
        excluded_codes.add(
            "URL_MANY_DIGITS"
        )

    return [
        item
        for item in structural_evidence
        if item.code not in excluded_codes
    ]


def analyze_url(
    raw_url: str,
) -> UrlAnalysisResult:
    """
    Выполняет текущую версию URL-анализа.
    """

    normalized = normalize_url(
        raw_url
    )

    structural_evidence = (
        evaluate_url_heuristics(
            normalized
        )
    )

    impersonation_evidence = (
        evaluate_domain_impersonation(
            normalized
        )
    )

    structural_evidence = (
        remove_duplicate_identity_signals(
            structural_evidence=(
                structural_evidence
            ),
            impersonation_evidence=(
                impersonation_evidence
            ),
        )
    )

    evidence = [
        *structural_evidence,
        *impersonation_evidence,
    ]

    evidence.sort(
        key=lambda item: item.score,
        reverse=True,
    )

    heuristic_score = min(
        sum(
            item.score
            for item in evidence
        ),
        100,
    )

    ml_analysis = analyze_url_with_ml(
        normalized
    )

    threat_intelligence = (
        analyze_url_with_threat_intelligence(
            normalized
        )
    )

    ml_probability = (
        ml_analysis.probability
        if ml_analysis.status == "available"
        else None
    )

    ml_threshold = (
        ml_analysis.threshold
        if ml_analysis.status == "available"
        else None
    )

    threat_intelligence_score = (
        threat_intelligence.risk_score
        if (
            threat_intelligence.status
            == "available"
            and threat_intelligence.matched
        )
        else None
    )

    score_before_trust = (
        calculate_combined_url_risk(
            heuristic_score=heuristic_score,
            ml_probability=ml_probability,
            ml_threshold=ml_threshold,
            threat_intelligence_score=(
                threat_intelligence_score
            ),
        )
    )

    has_high_severity_evidence = any(
        item.severity == "high"
        for item in evidence
    )

    if threat_intelligence.matched:
        trust_signal = None

    else:
        trust_signal = calculate_trust_signal(
            score_before_trust=(
                score_before_trust
            ),
            has_high_severity_evidence=(
                has_high_severity_evidence
            ),
            normalized_url=normalized,
        )

    trust_signals: list[
        TrustSignal
    ] = []

    if trust_signal is not None:
        trust_signals.append(
            trust_signal
        )

    trust_adjustment = sum(
        item.applied_adjustment
        for item in trust_signals
    )

    final_score = max(
        0,
        min(
            score_before_trust
            + trust_adjustment,
            100,
        ),
    )

    (
        risk_level,
        verdict,
        summary,
    ) = determine_verdict(
        final_score
    )

    return UrlAnalysisResult(
        input_url=raw_url,
        normalized=normalized,

        heuristic_score=(
            heuristic_score
        ),

        ml_analysis=(
            ml_analysis
        ),
        threat_intelligence=(
            threat_intelligence
        ),

        score_before_trust=(
            score_before_trust
        ),

        trust_adjustment=(
            trust_adjustment
        ),

        score=final_score,
        risk_level=risk_level,
        verdict=verdict,
        summary=summary,

        evidence=evidence,
        trust_signals=trust_signals,

        analyzer_version=(
            "url-heuristics-ml-whitelist-1.5"
        ),
)