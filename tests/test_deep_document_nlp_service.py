from __future__ import annotations

from app.analyzers.file import (
    deep_document_nlp_service,
)


class FakeClassifier:
    """
    Не загружает настоящую модель.
    """

    def __call__(
        self,
        texts,
        *,
        candidate_labels,
        multi_label,
        hypothesis_template,
    ):
        assert multi_label is False

        assert len(
            candidate_labels
        ) == 2

        assert (
            "фрагмент документа"
            in hypothesis_template
        )

        results = []

        for index, _text in enumerate(
            texts
        ):
            phishing_score = (
                0.20
                if index == 0
                else 0.82
            )

            results.append(
                {
                    "labels": [
                        deep_document_nlp_service
                        .PHISHING_LABEL,

                        deep_document_nlp_service
                        .SAFE_LABEL,
                    ],

                    "scores": [
                        phishing_score,
                        1.0
                        - phishing_score,
                    ],
                }
            )

        return results


def test_deep_uses_existing_text_classifier(
    monkeypatch,
) -> None:

    monkeypatch.setenv(
        "DEEP_DOCUMENT_NLP_ENABLED",
        "true",
    )

    monkeypatch.setattr(
        deep_document_nlp_service,
        "get_text_nlp_classifier",
        lambda: FakeClassifier(),
    )

    monkeypatch.setattr(
        deep_document_nlp_service,
        "get_text_nlp_model_name",
        lambda: (
            "MoritzLaurer/"
            "mDeBERTa-v3-base-mnli-xnli"
        ),
    )

    text = (
        "Начало документа. "
        + ("Обычный текст. " * 300)
        + (
            "СРОЧНО подтвердите пароль "
            "по ссылке."
        )
        + (" Продолжение." * 300)
    )

    result = (
        deep_document_nlp_service
        .analyze_document_with_deep_nlp(
            text
        )
    )

    assert (
        result.status
        == "available"
    )

    assert (
        result.model_name
        == (
            "MoritzLaurer/"
            "mDeBERTa-v3-base-mnli-xnli"
        )
    )

    assert (
        result.mode
        == "deep"
    )


def test_deep_keeps_strongest_fragment_separate(
    monkeypatch,
) -> None:

    monkeypatch.setenv(
        "DEEP_DOCUMENT_NLP_ENABLED",
        "true",
    )

    monkeypatch.setattr(
        deep_document_nlp_service,
        "get_text_nlp_classifier",
        lambda: FakeClassifier(),
    )

    monkeypatch.setattr(
        deep_document_nlp_service,
        "get_text_nlp_model_name",
        lambda: "test-mdeberta",
    )

    text = (
        "Начало. "
        + ("обычный текст " * 400)
        + "СРОЧНО подтвердите пароль."
        + (" продолжение " * 400)
    )

    result = (
        deep_document_nlp_service
        .analyze_document_with_deep_nlp(
            text
        )
    )

    assert (
        result.strongest_fragment_probability
        == 0.82
    )

    assert (
        result.phishing_probability
        is not None
    )

    assert (
        result.phishing_probability
        <= 0.82
    )

    assert (
        result.decision
        == "phishing"
    )

    assert (
        result.predicted_phishing
        is True
    )


def test_deep_result_does_not_store_fragment_text(
    monkeypatch,
) -> None:

    monkeypatch.setenv(
        "DEEP_DOCUMENT_NLP_ENABLED",
        "true",
    )

    monkeypatch.setattr(
        deep_document_nlp_service,
        "get_text_nlp_classifier",
        lambda: FakeClassifier(),
    )

    monkeypatch.setattr(
        deep_document_nlp_service,
        "get_text_nlp_model_name",
        lambda: "test-mdeberta",
    )

    secret_marker = (
        "VERY_PRIVATE_SECRET_TEXT_123456"
    )

    text = (
        secret_marker
        + (" обычный текст " * 300)
    )

    result = (
        deep_document_nlp_service
        .analyze_document_with_deep_nlp(
            text
        )
    )

    serialized = (
        result.model_dump_json()
    )

    assert (
        secret_marker
        not in serialized
    )


def test_deep_disabled_does_not_load_model(
    monkeypatch,
) -> None:

    monkeypatch.setenv(
        "DEEP_DOCUMENT_NLP_ENABLED",
        "false",
    )

    def fail_if_called():
        raise AssertionError(
            "Classifier не должен загружаться."
        )

    monkeypatch.setattr(
        deep_document_nlp_service,
        "get_text_nlp_classifier",
        fail_if_called,
    )

    result = (
        deep_document_nlp_service
        .analyze_document_with_deep_nlp(
            "Тестовый документ"
        )
    )

    assert (
        result.status
        == "disabled"
    )


def test_empty_document_does_not_run_inference(
    monkeypatch,
) -> None:

    monkeypatch.setenv(
        "DEEP_DOCUMENT_NLP_ENABLED",
        "true",
    )

    def fail_if_called():
        raise AssertionError(
            "Для пустого текста "
            "classifier не нужен."
        )

    monkeypatch.setattr(
        deep_document_nlp_service,
        "get_text_nlp_classifier",
        fail_if_called,
    )

    result = (
        deep_document_nlp_service
        .analyze_document_with_deep_nlp(
            "   "
        )
    )

    assert (
        result.status
        == "empty"
    )

    assert (
        result.selected_fragment_count
        == 0
    )