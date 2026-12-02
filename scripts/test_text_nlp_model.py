from app.analyzers.text.nlp_service import (
    analyze_text_with_nlp,
    initialize_text_nlp_service,
)


TEST_TEXT = (
    "Для завершения проверки учётной записи "
    "передайте сотруднику код подтверждения, "
    "который только что поступил вам в SMS. "
    "Не обсуждайте этот запрос с коллегами."
)


def main() -> None:
    print("=" * 70)
    print("ПРОВЕРКА TEXT NLP")
    print("=" * 70)

    loaded = (
        initialize_text_nlp_service()
    )

    print(
        "Модель загружена:",
        loaded,
    )

    result = analyze_text_with_nlp(
        TEST_TEXT
    )

    print(
        "Статус:",
        result.status,
    )

    print(
        "Модель:",
        result.model_name,
    )

    print(
        "Фишинг:",
        result
        .phishing_probability_percent,
        "%",
    )

    print(
        "NLP-риск:",
        result.risk_score,
    )

    print(
        "Решение:",
        result.predicted_phishing,
    )

    print("\nКатегории:")

    for category in result.categories:
        print(
            "-",
            category.code,
            category.score_percent,
            "%",
            "DETECTED"
            if category.detected
            else "",
        )


if __name__ == "__main__":
    main()