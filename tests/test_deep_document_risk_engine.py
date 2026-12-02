from __future__ import annotations

import pytest

from app.services.deep_document_risk_engine import (
    aggregate_deep_fragment_probabilities,
)


def test_single_borderline_fragment_is_uncertain() -> None:

    result = (
        aggregate_deep_fragment_probabilities(
            [
                0.6481,
                0.5431,
                0.5329,
                0.4917,
                0.3195,
            ],

            phishing_threshold=0.60,

            strong_fragment_threshold=0.80,
        )
    )

    assert (
        result.strongest_probability
        == pytest.approx(
            0.6481
        )
    )

    assert (
        result.document_probability
        < 0.60
    )

    assert (
        result.supporting_fragment_count
        == 1
    )

    assert (
        result.strong_fragment_count
        == 0
    )

    assert (
        result.decision
        == "uncertain"
    )

    assert (
        result.predicted_phishing
        is False
    )


def test_two_supporting_fragments_confirm_phishing() -> None:

    result = (
        aggregate_deep_fragment_probabilities(
            [
                0.72,
                0.66,
                0.30,
            ],

            phishing_threshold=0.60,

            strong_fragment_threshold=0.80,
        )
    )

    assert (
        result.supporting_fragment_count
        == 2
    )

    assert (
        result.decision
        == "phishing"
    )

    assert (
        result.predicted_phishing
        is True
    )


def test_single_strong_fragment_confirms_phishing() -> None:

    result = (
        aggregate_deep_fragment_probabilities(
            [
                0.91,
                0.24,
                0.18,
            ],

            phishing_threshold=0.60,

            strong_fragment_threshold=0.80,
        )
    )

    assert (
        result.strong_fragment_count
        == 1
    )

    assert (
        result.decision
        == "phishing"
    )

    assert (
        result.predicted_phishing
        is True
    )


def test_moderate_fragment_is_uncertain() -> None:

    result = (
        aggregate_deep_fragment_probabilities(
            [
                0.51,
            ],

            phishing_threshold=0.60,

            strong_fragment_threshold=0.80,
        )
    )

    assert (
        result.decision
        == "uncertain"
    )

    assert (
        result.predicted_phishing
        is False
    )


def test_low_fragments_are_not_phishing() -> None:

    result = (
        aggregate_deep_fragment_probabilities(
            [
                0.31,
                0.20,
                0.11,
            ],

            phishing_threshold=0.60,

            strong_fragment_threshold=0.80,
        )
    )

    assert (
        result.decision
        == "not_phishing"
    )

    assert (
        result.predicted_phishing
        is False
    )


def test_empty_probabilities_are_rejected() -> None:

    with pytest.raises(
        ValueError
    ):
        aggregate_deep_fragment_probabilities(
            [],

            phishing_threshold=0.60,

            strong_fragment_threshold=0.80,
        )