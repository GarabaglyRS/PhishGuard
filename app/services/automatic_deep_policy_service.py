from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.db.models.analysis import (
    FileAnalysisRecord,
)
from app.services.deep_analysis_recommendation_service import (
    calculate_deep_analysis_recommendation,
)


@dataclass(
    frozen=True
)
class AutomaticDeepPolicyDecision:
    """
    Решение именно автоматической
    политики запуска Deep.

    Оно НЕ является phishing verdict
    и НЕ изменяет Fast risk.
    """

    trigger: bool

    recommendation_level: str

    reasons: list[
        dict[str, Any]
    ]


def _normalize_risk_level(
    value,
) -> str:

    return str(
        getattr(
            value,
            "value",
            value,
        )
        or ""
    ).lower()


def _has_decisive_non_nlp_signal(
    source: FileAnalysisRecord,
) -> bool:
    """
    Сильный независимый сигнал,
    которому не требуется Deep
    для подтверждения.
    """

    strong_structure = (
        source.structural_score
        >= 60

        or source.has_javascript

        or source.has_launch_action
    )

    strong_url = (
        source.url_score
        >= 60
    )

    return (
        strong_structure
        or strong_url
    )


def _is_nlp_uncertain(
    source: FileAnalysisRecord,
) -> bool:

    probability = (
        source
        .text_nlp_phishing_probability
    )

    if probability is None:
        return False

    return (
        0.45
        <= probability
        <= 0.75
    )


def _has_nlp_conflict(
    source: FileAnalysisRecord,
) -> bool:

    probability = (
        source
        .text_nlp_phishing_probability
    )

    if (
        probability is None
        or probability >= 0.45
    ):
        return False

    suspicious_text = (
        source.text_heuristic_score
        >= 25
    )

    suspicious_structure = (
        25
        <= source.structural_score
        < 60

        and not source.has_javascript

        and not source.has_launch_action
    )

    suspicious_url = (
        25
        <= source.url_score
        < 60
    )

    return (
        suspicious_text
        or suspicious_structure
        or suspicious_url
    )


def _is_high_mainly_text(
    source: FileAnalysisRecord,
) -> bool:

    high_mainly_text = (
        source.text_score
        >= 60

        and source.structural_score
        < 25

        and source.url_score
        < 25
    )

    high_mainly_nlp = (
        source.text_nlp_score
        >= 60

        and source.text_heuristic_score
        < 25

        and source.structural_score
        < 25

        and source.url_score
        < 25
    )

    return (
        high_mainly_text
        or high_mainly_nlp
    )


def _build_trigger_reasons(
    *,
    source: FileAnalysisRecord,
    risk_level: str,
) -> list[
    dict[str, Any]
]:
    """
    Формирует только privacy-safe
    причины автоматического запуска.

    Исходный текст документа
    сюда не попадает.
    """

    reasons: list[
        dict[str, Any]
    ] = []

    if source.analysis_limited:

        reasons.append(
            {
                "code": (
                    "analysis_limited"
                ),

                "title": (
                    "Fast-анализ документа "
                    "выполнен с ограничениями"
                ),
            }
        )

    if risk_level == "medium":

        reasons.append(
            {
                "code": (
                    "medium_fast_risk"
                ),

                "title": (
                    "Fast-анализ дал "
                    "неоднозначный уровень риска"
                ),
            }
        )

    if (
        risk_level == "high"
        and _is_high_mainly_text(
            source
        )
    ):

        reasons.append(
            {
                "code": (
                    "text_driven_high"
                ),

                "title": (
                    "Высокий Fast-риск "
                    "в основном сформирован "
                    "текстовой/NLP-составляющей"
                ),
            }
        )

    if _is_nlp_uncertain(
        source
    ):

        reasons.append(
            {
                "code": (
                    "nlp_uncertainty"
                ),

                "title": (
                    "Fast NLP находится "
                    "в зоне неопределённости"
                ),
            }
        )

    if (
        source.text_nlp_status
        in {
            "unavailable",
            "disabled",
        }

        and source.text_score
        > 0
    ):

        reasons.append(
            {
                "code": (
                    "nlp_unavailable"
                ),

                "title": (
                    "Fast NLP не предоставил "
                    "полноценный семантический "
                    "результат"
                ),
            }
        )

    if _has_nlp_conflict(
        source
    ):

        reasons.append(
            {
                "code": (
                    "signal_conflict"
                ),

                "title": (
                    "NLP и другие компоненты "
                    "Fast-анализа дают "
                    "противоречивые сигналы"
                ),
            }
        )

    if not reasons:

        reasons.append(
            {
                "code": (
                    "deep_policy_recommendation"
                ),

                "title": (
                    "Fast-результат требует "
                    "дополнительного "
                    "содержательного анализа"
                ),
            }
        )

    return reasons


def evaluate_automatic_deep_policy(
    source: FileAnalysisRecord,
) -> AutomaticDeepPolicyDecision:
    """
    Определяет, должен ли автоматический
    контур запустить Deep Analysis PDF.

    ВАЖНО:

    - функция не меняет Fast score;
    - функция не вычисляет Decision Policy;
    - сильный structural/URL сигнал
      не требует Deep для подтверждения;
    - LOW не отправляется в Deep
      только из-за того, что Deep доступен.
    """

    risk_level = (
        _normalize_risk_level(
            source.risk_level
        )
    )

    recommendation = (
        calculate_deep_analysis_recommendation(
            final_score=(
                source.final_score
            ),

            risk_level=(
                risk_level
            ),

            analysis_limited=(
                source.analysis_limited
            ),

            structural_score=(
                source.structural_score
            ),

            text_score=(
                source.text_score
            ),

            url_score=(
                source.url_score
            ),

            text_heuristic_score=(
                source.text_heuristic_score
            ),

            nlp_score=(
                source.text_nlp_score
            ),

            nlp_status=(
                source.text_nlp_status
            ),

            nlp_phishing_probability=(
                source
                .text_nlp_phishing_probability
            ),

            has_javascript=(
                source.has_javascript
            ),

            has_open_action=(
                source.has_open_action
            ),

            has_additional_actions=(
                source
                .has_additional_actions
            ),

            has_launch_action=(
                source.has_launch_action
            ),

            embedded_file_count=(
                source.embedded_file_count
            ),
        )
    )

    decisive_signal = (
        _has_decisive_non_nlp_signal(
            source
        )
    )

    # -------------------------------------------------
    # 1. Сильный независимый Fast-сигнал
    #
    # Deep может быть полезен как enrichment,
    # но автоматическому контуру не нужно
    # тратить ресурсы на его подтверждение.
    # -------------------------------------------------

    if decisive_signal:

        return (
            AutomaticDeepPolicyDecision(
                trigger=False,

                recommendation_level=(
                    recommendation.level
                ),

                reasons=[],
            )
        )

    # -------------------------------------------------
    # 2. Strong recommendation
    # -------------------------------------------------

    trigger = (
        recommendation
        .strongly_recommended
    )

    # -------------------------------------------------
    # 3. Неоднозначный MEDIUM
    #
    # Обычная recommendation при MEDIUM
    # тоже является основанием Auto Deep.
    # -------------------------------------------------

    if (
        not trigger
        and risk_level == "medium"
        and recommendation.recommended
    ):
        trigger = True

    # -------------------------------------------------
    # 4. Ограниченный Fast + реальный риск
    #
    # LOW с одним только analysis_limited
    # автоматически в Deep не отправляем.
    # -------------------------------------------------

    if (
        not trigger

        and source.analysis_limited

        and source.final_score
        >= 25

        and recommendation.recommended
    ):
        trigger = True

    if not trigger:

        return (
            AutomaticDeepPolicyDecision(
                trigger=False,

                recommendation_level=(
                    recommendation.level
                ),

                reasons=[],
            )
        )

    return (
        AutomaticDeepPolicyDecision(
            trigger=True,

            recommendation_level=(
                recommendation.level
            ),

            reasons=(
                _build_trigger_reasons(
                    source=source,
                    risk_level=(
                        risk_level
                    ),
                )
            ),
        )
    )