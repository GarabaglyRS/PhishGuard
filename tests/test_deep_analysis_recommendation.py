from __future__ import annotations

from app.services.deep_analysis_recommendation_service import (
    calculate_deep_analysis_recommendation,
)


def test_deep_is_always_available_for_low_result() -> None:

    result = (
        calculate_deep_analysis_recommendation(
            final_score=10,
            risk_level="low",

            analysis_limited=False,

            structural_score=0,
            text_score=10,
            url_score=0,

            text_heuristic_score=0,
            nlp_score=10,

            nlp_status="available",
            nlp_phishing_probability=0.30,
        )
    )

    assert result.available is True

    assert (
        result.level
        == "optional"
    )

    assert (
        result.recommended
        is False
    )


def test_limited_medium_document_strongly_recommends_deep() -> None:

    result = (
        calculate_deep_analysis_recommendation(
            final_score=45,
            risk_level="medium",

            analysis_limited=True,

            structural_score=10,
            text_score=45,
            url_score=0,

            text_heuristic_score=20,
            nlp_score=45,

            nlp_status="available",
            nlp_phishing_probability=0.62,
        )
    )

    assert result.available is True

    assert (
        result.level
        == "strongly_recommended"
    )

    assert (
        result.strongly_recommended
        is True
    )


def test_high_mainly_nlp_strongly_recommends_deep() -> None:

    result = (
        calculate_deep_analysis_recommendation(
            final_score=76,
            risk_level="high",

            analysis_limited=False,

            structural_score=0,
            text_score=76,
            url_score=0,

            text_heuristic_score=0,
            nlp_score=76,

            nlp_status="available",
            nlp_phishing_probability=0.81,
        )
    )

    assert (
        result.level
        == "strongly_recommended"
    )

    assert (
        result.strongly_recommended
        is True
    )


def test_high_launch_signal_does_not_require_deep() -> None:

    result = (
        calculate_deep_analysis_recommendation(
            final_score=90,
            risk_level="high",

            analysis_limited=False,

            structural_score=90,
            text_score=0,
            url_score=0,

            text_heuristic_score=0,
            nlp_score=0,

            nlp_status="available",
            nlp_phishing_probability=0.15,

            has_launch_action=True,
        )
    )

    assert result.available is True

    assert (
        result.level
        == "optional"
    )

    assert (
        result.strongly_recommended
        is False
    )


def test_uncertain_nlp_recommends_deep() -> None:

    result = (
        calculate_deep_analysis_recommendation(
            final_score=20,
            risk_level="low",

            analysis_limited=False,

            structural_score=0,
            text_score=20,
            url_score=0,

            text_heuristic_score=0,
            nlp_score=20,

            nlp_status="available",
            nlp_phishing_probability=0.55,
        )
    )

    assert (
        result.level
        == "recommended"
    )

    assert (
        result.recommended
        is True
    )


def test_conflict_between_nlp_and_other_signal_recommends_deep() -> None:

    result = (
        calculate_deep_analysis_recommendation(
            final_score=40,
            risk_level="medium",

            analysis_limited=False,

            structural_score=0,
            text_score=40,
            url_score=0,

            text_heuristic_score=40,
            nlp_score=0,

            nlp_status="available",
            nlp_phishing_probability=0.20,
        )
    )

    assert (
        result.level
        == "strongly_recommended"
    )