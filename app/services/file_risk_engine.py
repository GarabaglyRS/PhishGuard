from __future__ import annotations


def clamp_file_score(
    value: int | float,
) -> int:
    return max(
        0,
        min(
            round(value),
            100,
        ),
    )


def calculate_file_risk(
    *,
    structural_score: int,
    text_score: int,
    url_score: int,
) -> int:
    """
    Объединяет независимые компоненты
    анализа файла.

    Один сильный сигнал сохраняется.
    Несколько независимых сигналов
    повышают итоговую уверенность.
    """

    components = sorted(
        [
            clamp_file_score(
                structural_score
            ),
            clamp_file_score(
                text_score
            ),
            clamp_file_score(
                url_score
            ),
        ],
        reverse=True,
    )

    strongest = components[0]

    high_components = sum(
        component >= 60
        for component in components
    )

    medium_components = sum(
        component >= 25
        for component in components
    )

    if high_components >= 2:
        return clamp_file_score(
            strongest + 15
        )

    if high_components == 1:
        if components[1] >= 40:
            return clamp_file_score(
                strongest + 10
            )

        return strongest

    final_score = strongest

    if medium_components >= 2:
        final_score += 5

    # Одни только medium-сигналы
    # не создают high автоматически.
    final_score = min(
        final_score,
        59,
    )

    return clamp_file_score(
        final_score
    )