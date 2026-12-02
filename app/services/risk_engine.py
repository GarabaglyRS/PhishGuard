from __future__ import annotations


# Итоговые URL-веса.
#
# Значения выбраны на validation set
# до открытия final test и после T6
# больше не перенастраиваются.
HEURISTIC_WEIGHT = 0.10
ML_WEIGHT = 0.30
THREAT_INTELLIGENCE_WEIGHT = 0.60

DEFAULT_ML_THRESHOLD = 0.50


def clamp_score(
    score: float,
) -> int:
    """
    Ограничивает значение диапазоном 0–100.
    """

    return max(
        0,
        min(
            round(score),
            100,
        ),
    )


def calculate_ml_risk_score(
    *,
    ml_probability: float,
    ml_threshold: float,
) -> float:
    """
    Преобразует ML-вероятность
    в оценку риска для Risk Engine.
    """

    probability = max(
        0.0,
        min(
            float(ml_probability),
            1.0,
        ),
    )

    threshold = max(
        0.01,
        min(
            float(ml_threshold),
            0.99,
        ),
    )

    if probability <= threshold:
        return 0.0

    normalized_risk = (
        probability
        - threshold
    ) / (
        1.0
        - threshold
    )

    return (
        normalized_risk
        * 100
    )


def calculate_combined_url_risk(
    *,
    heuristic_score: int,
    ml_probability: float | None,
    ml_threshold: float | None = None,
    threat_intelligence_score: int | None = None,
) -> int:
    """
    Объединяет эвристики, ML
    и Threat Intelligence.

    Отсутствующий источник не считается
    нулевым риском и не входит в знаменатель.

    Явный эвристический или TI-риск
    не может быть уменьшен другим источником.
    """

    heuristic_score = (
        clamp_score(
            heuristic_score
        )
    )

    weighted_sum = (
        heuristic_score
        * HEURISTIC_WEIGHT
    )

    available_weight = (
        HEURISTIC_WEIGHT
    )

    minimum_score = (
        heuristic_score
    )

    if ml_probability is not None:

        effective_threshold = (
            DEFAULT_ML_THRESHOLD
            if ml_threshold is None
            else ml_threshold
        )

        ml_risk_score = (
            calculate_ml_risk_score(
                ml_probability=(
                    ml_probability
                ),
                ml_threshold=(
                    effective_threshold
                ),
            )
        )

        weighted_sum += (
            ml_risk_score
            * ML_WEIGHT
        )

        available_weight += (
            ML_WEIGHT
        )

    if (
        threat_intelligence_score
        is not None
    ):

        normalized_ti_score = (
            clamp_score(
                threat_intelligence_score
            )
        )

        weighted_sum += (
            normalized_ti_score
            * THREAT_INTELLIGENCE_WEIGHT
        )

        available_weight += (
            THREAT_INTELLIGENCE_WEIGHT
        )

        minimum_score = max(
            minimum_score,
            normalized_ti_score,
        )

    weighted_score = (
        weighted_sum
        / available_weight
    )

    final_score = max(
        minimum_score,
        weighted_score,
    )

    return clamp_score(
        final_score
    )