from __future__ import annotations

import app.analyzers.file.document_nlp_service as document_nlp

from app.services.text_risk_engine import (
    calculate_nlp_risk_score,
)


class FakeDocumentClassifier:
    """
    Не загружает настоящую модель.

    Первый вызов:
    phishing class низкий.

    Второй вызов:
    одна semantic category очень высокая.

    Это позволяет проверить,
    что category НЕ превращается
    в самостоятельный NLP risk.
    """

    def __init__(
        self,
    ) -> None:
        self.call_count = 0

    def __call__(
        self,
        texts,
        *,
        candidate_labels,
        multi_label,
        hypothesis_template,
    ):
        self.call_count += 1

        if isinstance(
            texts,
            str,
        ):
            texts = [
                texts
            ]

        results = []

        if self.call_count == 1:

            for text in texts:
                results.append(
                    {
                        "sequence": text,
                        "labels": [
                            document_nlp.PHISHING_LABEL,
                            document_nlp.SAFE_LABEL,
                        ],
                        "scores": [
                            0.20,
                            0.80,
                        ],
                    }
                )

            return results

        action_label = (
            document_nlp
            .CATEGORY_LABELS[
                "action"
            ]
        )

        for text in texts:
            scores = [
                (
                    0.99
                    if label
                    == action_label
                    else 0.01
                )
                for label
                in candidate_labels
            ]

            results.append(
                {
                    "sequence": text,
                    "labels": list(
                        candidate_labels
                    ),
                    "scores": scores,
                }
            )

        return results


def test_document_model_is_independent_from_text_model(
    monkeypatch,
) -> None:

    monkeypatch.setenv(
        "TEXT_NLP_MODEL",
        "text-model",
    )

    monkeypatch.setenv(
        "DOCUMENT_NLP_MODEL",
        "document-model",
    )

    assert (
        document_nlp
        .get_document_nlp_model_name()
        == "document-model"
    )


def test_long_document_uses_beginning_middle_end() -> None:

    text = (
        "A" * 5000
        + "MIDDLE"
        + "B" * 5000
    )

    (
        fragments,
        limited,
    ) = (
        document_nlp
        .select_document_fragments(
            text,
            chunk_size=1000,
            max_chunks=3,
        )
    )

    assert limited is True

    assert len(
        fragments
    ) == 3

    assert fragments[
        0
    ].startswith(
        "A"
    )

    assert fragments[
        -1
    ].endswith(
        "B"
    )


def test_high_category_does_not_raise_nlp_risk(
    monkeypatch,
) -> None:

    monkeypatch.setenv(
        "DOCUMENT_NLP_ENABLED",
        "true",
    )

    monkeypatch.setenv(
        "DOCUMENT_NLP_MODEL",
        "fake-document-model",
    )

    monkeypatch.setenv(
        "DOCUMENT_NLP_PHISHING_THRESHOLD",
        "0.60",
    )

    monkeypatch.setenv(
        "DOCUMENT_NLP_CATEGORY_THRESHOLD",
        "0.55",
    )

    fake_classifier = (
        FakeDocumentClassifier()
    )

    monkeypatch.setattr(
        document_nlp,
        "_DOCUMENT_CLASSIFIER",
        fake_classifier,
    )

    monkeypatch.setattr(
        document_nlp,
        "_DOCUMENT_MODEL_LOAD_ATTEMPTED",
        True,
    )

    result = (
        document_nlp
        .analyze_document_with_nlp(
            "Тестовый текст документа."
        )
    )

    assert (
        result.status
        == "available"
    )

    assert (
        result.phishing_probability
        == 0.20
    )

    expected_risk = (
        calculate_nlp_risk_score(
            phishing_probability=0.20,
            threshold=0.60,
        )
    )

    assert (
        result.risk_score
        == expected_risk
    )

    assert (
        result.risk_score
        == 0
    )

    assert (
        result.categories[
            0
        ].score
        == 0.99
    )

    assert (
        result.categories[
            0
        ].detected
        is True
    )