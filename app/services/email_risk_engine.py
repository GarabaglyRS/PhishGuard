from __future__ import annotations


def clamp_email_score(
    value: int | float,
) -> int:
    """
    Ограничивает риск диапазоном 0–100.
    """

    return max(
        0,
        min(
            round(value),
            100,
        ),
    )


def calculate_email_risk(
    *,
    header_score: int,
    text_score: int,
    url_score: int,
    attachment_score: int,
) -> int:
    """
    Объединяет независимые компоненты
    анализа электронного письма.

    Ключевой принцип:

    Два умеренных сигнала не должны
    автоматически превращаться
    в высокий риск.

    Высокий итоговый уровень требует
    хотя бы одного действительно
    сильного компонента.
    """

    components = [
        clamp_email_score(
            header_score
        ),
        clamp_email_score(
            text_score
        ),
        clamp_email_score(
            url_score
        ),
        clamp_email_score(
            attachment_score
        ),
    ]

    components.sort(
        reverse=True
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

    # -----------------------------------------
    # Есть хотя бы один сильный сигнал.
    # -----------------------------------------

    if high_components >= 1:
        final_score = strongest

        if high_components >= 2:
            final_score += 15

        elif (
            len(components) > 1
            and components[1] >= 40
        ):
            final_score += 10

        return clamp_email_score(
            final_score
        )

    # -----------------------------------------
    # Только слабые / средние сигналы.
    #
    # Они могут повышать уверенность,
    # но не должны сами по себе
    # переводить письмо в high.
    # -----------------------------------------

    final_score = strongest

    if medium_components >= 3:
        final_score += 10

    elif medium_components >= 2:
        final_score += 5

    final_score = min(
        final_score,
        59,
    )

    return clamp_email_score(
        final_score
    )