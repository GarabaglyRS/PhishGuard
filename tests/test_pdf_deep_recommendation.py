from __future__ import annotations

from types import SimpleNamespace

from app.analyzers.file.pdf_analyzer import (
    build_pdf_deep_analysis_recommendation,
)


def make_text_analysis(
    *,
    text_score: int,
    nlp_score: int,
    nlp_status: str,
    phishing_probability: float | None,
):
    return SimpleNamespace(
        text_score=text_score,
        nlp_score=nlp_score,
        nlp_analysis=SimpleNamespace(
            status=nlp_status,
            phishing_probability=(
                phishing_probability
            ),
        ),
    )


def test_pdf_low_result_keeps_deep_available() -> None:

    text_analysis = make_text_analysis(
        text_score=0,
        nlp_score=0,
        nlp_status="available",
        phishing_probability=0.20,
    )

    result = (
        build_pdf_deep_analysis_recommendation(
            final_score=0,
            risk_level="low",
            analysis_limited=False,

            structural_score=0,
            text_score=0,
            url_score=0,

            text_analysis=text_analysis,

            has_javascript=False,
            has_open_action=False,
            has_additional_actions=False,
            has_launch_action=False,
            embedded_file_count=0,
        )
    )

    assert result.available is True

    assert (
        result.level
        == "optional"
    )


def test_pdf_limited_medium_recommends_deep_strongly() -> None:

    text_analysis = make_text_analysis(
        text_score=10,
        nlp_score=45,
        nlp_status="available",
        phishing_probability=0.62,
    )

    result = (
        build_pdf_deep_analysis_recommendation(
            final_score=45,
            risk_level="medium",
            analysis_limited=True,

            structural_score=0,
            text_score=45,
            url_score=0,

            text_analysis=text_analysis,

            has_javascript=False,
            has_open_action=False,
            has_additional_actions=False,
            has_launch_action=False,
            embedded_file_count=0,
        )
    )

    assert (
        result.level
        == "strongly_recommended"
    )


def test_pdf_high_nlp_recommends_deep_strongly() -> None:

    text_analysis = make_text_analysis(
        text_score=0,
        nlp_score=80,
        nlp_status="available",
        phishing_probability=0.84,
    )

    result = (
        build_pdf_deep_analysis_recommendation(
            final_score=80,
            risk_level="high",
            analysis_limited=False,

            structural_score=0,
            text_score=80,
            url_score=0,

            text_analysis=text_analysis,

            has_javascript=False,
            has_open_action=False,
            has_additional_actions=False,
            has_launch_action=False,
            embedded_file_count=0,
        )
    )

    assert (
        result.level
        == "strongly_recommended"
    )


def test_pdf_launch_keeps_deep_optional() -> None:

    text_analysis = make_text_analysis(
        text_score=0,
        nlp_score=0,
        nlp_status="available",
        phishing_probability=0.15,
    )

    result = (
        build_pdf_deep_analysis_recommendation(
            final_score=90,
            risk_level="high",
            analysis_limited=False,

            structural_score=90,
            text_score=0,
            url_score=0,

            text_analysis=text_analysis,

            has_javascript=False,
            has_open_action=False,
            has_additional_actions=False,
            has_launch_action=True,
            embedded_file_count=0,
        )
    )

    assert (
        result.level
        == "optional"
    )


def test_pdf_without_extractable_text_can_recommend_deep() -> None:

    result = (
        build_pdf_deep_analysis_recommendation(
            final_score=30,
            risk_level="medium",
            analysis_limited=True,

            structural_score=30,
            text_score=0,
            url_score=0,

            text_analysis=None,

            has_javascript=False,
            has_open_action=False,
            has_additional_actions=False,
            has_launch_action=False,
            embedded_file_count=0,
        )
    )

    assert result.available is True

    assert (
        result.level
        == "strongly_recommended"
    )