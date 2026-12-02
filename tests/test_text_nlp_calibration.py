from app.analyzers.text import (
    nlp_service,
)


class FakeZeroShotClassifier:
    def __call__(
        self,
        sequences,
        *,
        candidate_labels,
        multi_label,
        hypothesis_template,
    ):
        if not multi_label:
            return {
                "labels": [
                    nlp_service.PHISHING_LABEL,
                    nlp_service.SAFE_LABEL,
                ],
                "scores": [
                    0.6817,
                    0.3183,
                ],
            }

        labels = list(
            candidate_labels
        )

        scores = [
            0.99
        ] + [
            0.20
            for _ in labels[1:]
        ]

        return {
            "labels": labels,
            "scores": scores,
        }


def test_high_category_does_not_override_phishing_score(
    monkeypatch,
) -> None:
    monkeypatch.setenv(
        "TEXT_NLP_ENABLED",
        "true",
    )

    monkeypatch.setenv(
        "TEXT_NLP_PHISHING_THRESHOLD",
        "0.60",
    )

    monkeypatch.setenv(
        "TEXT_NLP_CATEGORY_THRESHOLD",
        "0.55",
    )

    monkeypatch.setattr(
        nlp_service,
        "_CLASSIFIER",
        FakeZeroShotClassifier(),
    )

    monkeypatch.setattr(
        nlp_service,
        "_MODEL_LOAD_ATTEMPTED",
        True,
    )

    result = (
        nlp_service
        .analyze_text_with_nlp(
            (
                "Техническое информационное "
                "сообщение о новых функциях."
            )
        )
    )

    assert (
        result.status
        == "available"
    )

    assert (
        result
        .phishing_probability_percent
        == 68.17
    )

    # Категория имеет 99%,
    # но больше не должна делать
    # NLP-риск около 99.
    assert (
        result.risk_score
        < 70
    )