# # from __future__ import annotations


# # def clamp_score(
# #     value: int | float,
# # ) -> int:
# #     """
# #     Ограничивает риск диапазоном 0–100.
# #     """

# #     return max(
# #         0,
# #         min(
# #             round(value),
# #             100,
# #         ),
# #     )


# # def calculate_combined_text_risk(
# #     *,
# #     text_score: int,
# #     url_score: int,
# # ) -> int:
# #     """
# #     Объединяет текстовые признаки
# #     и риск найденных URL.

# #     Правила:
# #     1. Опасная ссылка не должна быть скрыта
# #        низким текстовым риском.
# #     2. Сильная манипуляция не должна быть
# #        отменена безопасной ссылкой.
# #     3. Если подозрительны оба компонента,
# #        применяется небольшой бонус сочетания.
# #     """

# #     normalized_text_score = clamp_score(
# #         text_score
# #     )

# #     normalized_url_score = clamp_score(
# #         url_score
# #     )

# #     final_score = max(
# #         normalized_text_score,
# #         normalized_url_score,
# #     )

# #     if (
# #         normalized_text_score >= 60
# #         and normalized_url_score >= 60
# #     ):
# #         final_score += 15

# #     elif (
# #         normalized_text_score >= 25
# #         and normalized_url_score >= 25
# #     ):
# #         final_score += 10

# #     return clamp_score(
# #         final_score
# #     )

# from __future__ import annotations


# DEFAULT_NLP_THRESHOLD = 0.60


# def clamp_score(
#     value: int | float,
# ) -> int:
#     return max(
#         0,
#         min(
#             round(value),
#             100,
#         ),
#     )


# def calculate_nlp_risk_score(
#     *,
#     phishing_probability: float,
#     threshold: float = DEFAULT_NLP_THRESHOLD,
# ) -> int:
#     """
#     Преобразует zero-shot оценку модели
#     в риск 0–100.

#     Значение ниже порога не добавляет
#     NLP-риск.

#     Значение выше порога масштабируется
#     от 0 до 100.
#     """

#     probability = max(
#         0.0,
#         min(
#             float(phishing_probability),
#             1.0,
#         ),
#     )

#     threshold = max(
#         0.01,
#         min(
#             float(threshold),
#             0.99,
#         ),
#     )

#     if probability <= threshold:
#         return 0

#     normalized = (
#         probability - threshold
#     ) / (
#         1.0 - threshold
#     )

#     return clamp_score(
#         normalized * 100
#     )


# def calculate_combined_text_risk(
#     *,
#     text_score: int,
#     nlp_score: int | None,
#     url_score: int,
# ) -> int:
#     """
#     Объединяет три независимых сигнала:

#     - объяснимые текстовые эвристики;
#     - NLP;
#     - URL Analyzer.

#     Ни один сильный источник не может быть
#     уменьшен другим источником.
#     """

#     components = [
#         clamp_score(
#             text_score
#         ),
#         clamp_score(
#             url_score
#         ),
#     ]

#     if nlp_score is not None:
#         components.append(
#             clamp_score(
#                 nlp_score
#             )
#         )

#     final_score = max(
#         components
#     )

#     medium_components = sum(
#         score >= 25
#         for score in components
#     )

#     high_components = sum(
#         score >= 60
#         for score in components
#     )

#     if high_components >= 2:
#         final_score += 15

#     elif medium_components >= 2:
#         final_score += 10

#     return clamp_score(
#         final_score
#     )

from __future__ import annotations


def clamp_score(
    value: int | float,
) -> int:
    """
    Ограничивает значение диапазоном 0–100.
    """

    return max(
        0,
        min(
            round(value),
            100,
        ),
    )


def interpolate(
    *,
    value: float,
    input_min: float,
    input_max: float,
    output_min: float,
    output_max: float,
) -> float:
    """
    Линейно преобразует значение
    из одного диапазона в другой.
    """

    if input_max == input_min:
        return output_min

    position = (
        value - input_min
    ) / (
        input_max - input_min
    )

    return (
        output_min
        + position
        * (
            output_max
            - output_min
        )
    )


def calculate_nlp_risk_score(
    *,
    phishing_probability: float,
    threshold: float = 0.60,
) -> int:
    """
    Преобразует zero-shot confidence
    в риск 0–100.

    ВАЖНО:
    threshold используется для бинарного
    решения модели, но больше не является
    точкой, ниже которой риск мгновенно
    превращается в ноль.

    Временная калибровка:
    0–35%   -> 0
    35–50%  -> 0–20
    50–65%  -> 20–50
    65–80%  -> 50–75
    80–100% -> 75–100

    Позже эти интервалы будут откалиброваны
    по отдельной validation-выборке.
    """

    probability = max(
        0.0,
        min(
            float(
                phishing_probability
            ),
            1.0,
        ),
    )

    if probability <= 0.35:
        return 0

    if probability <= 0.50:
        return clamp_score(
            interpolate(
                value=probability,
                input_min=0.35,
                input_max=0.50,
                output_min=0,
                output_max=20,
            )
        )

    if probability <= 0.65:
        return clamp_score(
            interpolate(
                value=probability,
                input_min=0.50,
                input_max=0.65,
                output_min=20,
                output_max=50,
            )
        )

    if probability <= 0.80:
        return clamp_score(
            interpolate(
                value=probability,
                input_min=0.65,
                input_max=0.80,
                output_min=50,
                output_max=75,
            )
        )

    return clamp_score(
        interpolate(
            value=probability,
            input_min=0.80,
            input_max=1.0,
            output_min=75,
            output_max=100,
        )
    )


def calculate_combined_text_risk(
    *,
    text_score: int,
    nlp_score: int | None,
    url_score: int,
) -> int:
    """
    Объединяет:

    - эвристический текстовый риск;
    - NLP-риск;
    - риск URL.

    Сильный источник нельзя уменьшить
    результатом другого источника.
    """

    components = [
        clamp_score(
            text_score
        ),
        clamp_score(
            url_score
        ),
    ]

    if nlp_score is not None:
        components.append(
            clamp_score(
                nlp_score
            )
        )

    final_score = max(
        components
    )

    medium_components = sum(
        component >= 25
        for component in components
    )

    high_components = sum(
        component >= 60
        for component in components
    )

    if high_components >= 2:
        final_score += 15

    elif medium_components >= 2:
        final_score += 10

    return clamp_score(
        final_score
    )