from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


DeepRecommendationLevel = Literal[
    "optional",
    "recommended",
    "strongly_recommended",
]


class DeepAnalysisRecommendation(BaseModel):
    """
    Рекомендация запуска Deep Analysis.

    Deep доступен всегда.

    Этот объект НЕ меняет:
    - PDF score;
    - risk_level;
    - verdict;
    - structural risk;
    - URL risk.

    Он только объясняет,
    насколько полезен Deep Analysis.
    """

    available: bool = True

    level: DeepRecommendationLevel

    recommended: bool

    strongly_recommended: bool

    reasons: list[str] = Field(
        default_factory=list
    )

    message: str


def calculate_deep_analysis_recommendation(
    *,
    final_score: int,
    risk_level: str,
    analysis_limited: bool,

    structural_score: int,
    text_score: int,
    url_score: int,

    text_heuristic_score: int = 0,
    nlp_score: int = 0,

    nlp_status: str | None = None,
    nlp_phishing_probability: float | None = None,

    has_javascript: bool = False,
    has_open_action: bool = False,
    has_additional_actions: bool = False,
    has_launch_action: bool = False,
    embedded_file_count: int = 0,
) -> DeepAnalysisRecommendation:
    """
    Определяет, насколько рекомендуется
    Deep document analysis.

    Deep доступен ВСЕГДА.

    Сильные structural/URL-признаки
    не требуют Deep для подтверждения
    уже обнаруженного риска.

    Deep особенно полезен, когда:
    - анализ содержимого был ограничен;
    - основной риск идёт от текста/NLP;
    - Fast NLP находится в зоне неопределённости;
    - NLP конфликтует с другими
      НЕрешающими признаками;
    - NLP недоступен;
    - medium/high результат требует
      дополнительного анализа содержания.
    """

    reasons: list[str] = []

    strongly_recommended = False
    recommended = False

    # =====================================================
    # 1. СИЛЬНЫЕ НЕЗАВИСИМЫЕ ПРИЗНАКИ
    # =====================================================

    strong_structure = (
        structural_score >= 60
        or has_javascript
        or has_launch_action
    )

    strong_url = (
        url_score >= 60
    )

    decisive_non_nlp_signal = (
        strong_structure
        or strong_url
    )

    # =====================================================
    # 2. ANALYSIS LIMITED
    # =====================================================

    if analysis_limited:
        recommended = True

        reasons.append(
            "Быстрый анализ содержимого "
            "выполнялся с ограничениями."
        )

        if risk_level in {
            "medium",
            "high",
        }:
            strongly_recommended = True

            reasons.append(
                "Документ одновременно содержит "
                "риск и был проанализирован "
                "не полностью."
            )

    # =====================================================
    # 3. NLP STATUS
    # =====================================================

    if (
        nlp_status
        in {
            "unavailable",
            "disabled",
        }
        and text_score > 0
    ):
        recommended = True

        reasons.append(
            "Fast NLP не дал полноценного "
            "семантического результата."
        )

    # =====================================================
    # 4. NLP UNCERTAINTY
    #
    # Это пока рабочая зона.
    # Финальные значения будут определены
    # экспериментально в NLP-2D.
    # =====================================================

    nlp_uncertain = False

    if (
        nlp_phishing_probability
        is not None
    ):
        nlp_uncertain = (
            0.45
            <= nlp_phishing_probability
            <= 0.75
        )

    if nlp_uncertain:
        recommended = True

        reasons.append(
            "Fast NLP находится в зоне "
            "семантической неопределённости."
        )

        if risk_level in {
            "medium",
            "high",
        }:
            strongly_recommended = True

    # =====================================================
    # 5. КОНФЛИКТ NLP С ДРУГИМИ СИГНАЛАМИ
    #
    # ВАЖНО:
    #
    # сильный Launch / JavaScript /
    # structural >= 60 / URL >= 60
    # НЕ является причиной требовать Deep.
    #
    # Такой риск уже обнаружен независимо
    # от NLP.
    #
    # Конфликт учитываем только для
    # НЕрешающих medium-сигналов.
    # =====================================================

    nlp_low = (
        nlp_phishing_probability
        is not None
        and nlp_phishing_probability < 0.45
    )

    suspicious_text_heuristics = (
        text_heuristic_score >= 25
    )

    suspicious_but_not_decisive_structure = (
        structural_score >= 25
        and structural_score < 60
        and not has_javascript
        and not has_launch_action
    )

    suspicious_but_not_decisive_url = (
        url_score >= 25
        and url_score < 60
    )

    other_non_decisive_suspicious_signal = (
        suspicious_text_heuristics
        or suspicious_but_not_decisive_structure
        or suspicious_but_not_decisive_url
    )

    if (
        nlp_low
        and other_non_decisive_suspicious_signal
    ):
        recommended = True

        reasons.append(
            "Fast NLP оценивает текст низко, "
            "но другие компоненты обнаружили "
            "подозрительные признаки."
        )

        if risk_level in {
            "medium",
            "high",
        }:
            strongly_recommended = True

    # =====================================================
    # 6. HIGH В ОСНОВНОМ ИЗ-ЗА TEXT / NLP
    # =====================================================

    high_mainly_text = (
        text_score >= 60
        and structural_score < 25
        and url_score < 25
    )

    high_mainly_nlp = (
        nlp_score >= 60
        and text_heuristic_score < 25
        and structural_score < 25
        and url_score < 25
    )

    if (
        high_mainly_text
        or high_mainly_nlp
    ):
        recommended = True
        strongly_recommended = True

        reasons.append(
            "Высокий риск в основном связан "
            "с текстовой/NLP-составляющей. "
            "Deep Analysis нужен для более "
            "точного содержательного анализа."
        )

    # =====================================================
    # 7. ОБЩИЙ MEDIUM
    #
    # Если medium не объясняется уже
    # сильным независимым сигналом,
    # Deep полезен для уточнения.
    # =====================================================

    if (
        risk_level == "medium"
        and not decisive_non_nlp_signal
    ):
        recommended = True

        reasons.append(
            "Fast Analysis обнаружил "
            "подозрительные признаки."
        )

    # =====================================================
    # 8. HIGH БЕЗ РЕШАЮЩЕГО STRUCTURAL/URL SIGNAL
    # =====================================================

    if (
        risk_level == "high"
        and not decisive_non_nlp_signal
    ):
        recommended = True
        strongly_recommended = True

        reasons.append(
            "Высокий риск требует "
            "дополнительного содержательного "
            "анализа документа."
        )

    # =====================================================
    # 9. СИЛЬНАЯ СТРУКТУРА / URL
    #
    # Такой сигнал уже значим сам по себе.
    # Deep остаётся доступным,
    # но не нужен для его подтверждения.
    # =====================================================

    if decisive_non_nlp_signal:
        reasons.append(
            "Обнаружены сильные независимые "
            "структурные или URL-признаки. "
            "Deep Analysis может дать "
            "дополнительный контекст, "
            "но не требуется для подтверждения "
            "этих уже обнаруженных сигналов."
        )

    # =====================================================
    # 10. RESULT
    # =====================================================

    if strongly_recommended:
        level: DeepRecommendationLevel = (
            "strongly_recommended"
        )

        message = (
            "Глубокий анализ настоятельно "
            "рекомендуется для уточнения "
            "содержимого документа."
        )

    elif recommended:
        level = "recommended"

        message = (
            "Глубокий анализ рекомендуется "
            "для дополнительной проверки "
            "содержимого документа."
        )

    else:
        level = "optional"

        if decisive_non_nlp_signal:
            message = (
                "Глубокий анализ доступен. "
                "Основные сильные признаки "
                "риска уже обнаружены Fast "
                "Analysis, поэтому Deep "
                "не требуется для их "
                "подтверждения."
            )

        elif final_score < 25:
            message = (
                "Глубокий анализ доступен "
                "по желанию. Fast Analysis "
                "не обнаружил сильных "
                "признаков риска."
            )

        else:
            message = (
                "Глубокий анализ доступен "
                "для дополнительной проверки."
            )

    return DeepAnalysisRecommendation(
        available=True,

        level=level,

        recommended=(
            recommended
            or strongly_recommended
        ),

        strongly_recommended=(
            strongly_recommended
        ),

        reasons=reasons,

        message=message,
    )