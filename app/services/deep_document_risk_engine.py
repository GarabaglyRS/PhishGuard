from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from app.services.text_risk_engine import (
    calculate_nlp_risk_score,
)


DeepDocumentDecision = Literal[
    "not_phishing",
    "uncertain",
    "phishing",
]


DEFAULT_STRONG_FRAGMENT_THRESHOLD = 0.80

UNCERTAIN_FRAGMENT_THRESHOLD = 0.45


TOP_FRAGMENT_WEIGHTS = (
    0.50,
    0.30,
    0.20,
)


@dataclass(frozen=True)
class DeepDocumentAggregation:
    """
    Privacy-safe итог агрегации
    Deep NLP-фрагментов.

    Здесь нет исходного текста документа
    или самих текстов фрагментов.
    """

    document_probability: float

    strongest_probability: float

    risk_score: int

    decision: DeepDocumentDecision

    predicted_phishing: bool

    supporting_fragment_count: int

    strong_fragment_count: int

    uncertain_fragment_count: int

    aggregation_method: str


def clamp_probability(
    value: float,
) -> float:
    """
    Нормализует значение вероятности
    в диапазон 0..1.
    """

    return max(
        0.0,
        min(
            float(
                value
            ),
            1.0,
        ),
    )


def calculate_weighted_top_probability(
    probabilities: list[
        float
    ],
) -> float:
    """
    Рассчитывает document-level
    Deep score по трём наиболее
    подозрительным фрагментам.

    Используется weighted top-3:

    1 место: 50%
    2 место: 30%
    3 место: 20%

    Если фрагментов меньше трёх,
    веса автоматически нормализуются.
    """

    if not probabilities:
        raise ValueError(
            "Для Deep aggregation "
            "нужен хотя бы один фрагмент."
        )

    prepared = sorted(
        (
            clamp_probability(
                value
            )
            for value
            in probabilities
        ),
        reverse=True,
    )

    top_probabilities = (
        prepared[
            :len(
                TOP_FRAGMENT_WEIGHTS
            )
        ]
    )

    used_weights = (
        TOP_FRAGMENT_WEIGHTS[
            :len(
                top_probabilities
            )
        ]
    )

    weight_sum = sum(
        used_weights
    )

    weighted_sum = sum(
        probability
        * weight
        for probability, weight
        in zip(
            top_probabilities,
            used_weights,
        )
    )

    return (
        weighted_sum
        / weight_sum
    )


def aggregate_deep_fragment_probabilities(
    probabilities: list[
        float
    ],
    *,
    phishing_threshold: float,
    strong_fragment_threshold: float = (
        DEFAULT_STRONG_FRAGMENT_THRESHOLD
    ),
) -> DeepDocumentAggregation:
    """
    Формирует устойчивый итог Deep NLP.

    Основная идея:

    Один умеренно подозрительный
    фрагмент не должен автоматически
    определять весь документ.

    PHISHING:
    - хотя бы один очень сильный
      фрагмент >= strong threshold;
    - ИЛИ минимум два независимых
      фрагмента >= phishing threshold.

    UNCERTAIN:
    - один фрагмент >= phishing threshold;
    - ИЛИ присутствует хотя бы один
      фрагмент в зоне 0.45..threshold.

    NOT_PHISHING:
    - все Deep-фрагменты ниже 0.45.

    Document probability при этом
    считается отдельно как weighted top-3,
    а strongest fragment сохраняется
    отдельным показателем.
    """

    if not probabilities:
        raise ValueError(
            "Список Deep probabilities "
            "не может быть пустым."
        )

    threshold = clamp_probability(
        phishing_threshold
    )

    strong_threshold = max(
        threshold,
        clamp_probability(
            strong_fragment_threshold
        ),
    )

    prepared = [
        clamp_probability(
            probability
        )
        for probability
        in probabilities
    ]

    strongest_probability = max(
        prepared
    )

    document_probability = (
        calculate_weighted_top_probability(
            prepared
        )
    )

    supporting_fragment_count = sum(
        1
        for probability
        in prepared
        if probability >= threshold
    )

    strong_fragment_count = sum(
        1
        for probability
        in prepared
        if probability
        >= strong_threshold
    )

    uncertain_fragment_count = sum(
        1
        for probability
        in prepared
        if (
            UNCERTAIN_FRAGMENT_THRESHOLD
            <= probability
            < threshold
        )
    )

    if (
        strong_fragment_count
        >= 1
        or supporting_fragment_count
        >= 2
    ):
        decision: DeepDocumentDecision = (
            "phishing"
        )

    elif (
        supporting_fragment_count
        == 1
        or uncertain_fragment_count
        >= 1
    ):
        decision = (
            "uncertain"
        )

    else:
        decision = (
            "not_phishing"
        )

    risk_score = (
        calculate_nlp_risk_score(
            phishing_probability=(
                document_probability
            ),
            threshold=threshold,
        )
    )

    return DeepDocumentAggregation(
        document_probability=(
            document_probability
        ),

        strongest_probability=(
            strongest_probability
        ),

        risk_score=(
            risk_score
        ),

        decision=(
            decision
        ),

        predicted_phishing=(
            decision
            == "phishing"
        ),

        supporting_fragment_count=(
            supporting_fragment_count
        ),

        strong_fragment_count=(
            strong_fragment_count
        ),

        uncertain_fragment_count=(
            uncertain_fragment_count
        ),

        aggregation_method=(
            "weighted_top3_with_consensus_v1"
        ),
    )