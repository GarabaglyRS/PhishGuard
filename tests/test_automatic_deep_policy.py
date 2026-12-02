from __future__ import annotations

from types import SimpleNamespace

from app.services.automatic_deep_policy_service import (
    evaluate_automatic_deep_policy,
)


def make_source(
    *,
    final_score: int,
    risk_level: str,

    analysis_limited: bool = False,

    structural_score: int = 0,

    text_score: int = 0,

    url_score: int = 0,

    text_heuristic_score: int = 0,

    text_nlp_score: int = 0,

    text_nlp_status: str | None = (
        "available"
    ),

    text_nlp_phishing_probability: (
        float | None
    ) = 0.10,

    has_javascript: bool = False,

    has_open_action: bool = False,

    has_additional_actions: bool = False,

    has_launch_action: bool = False,

    embedded_file_count: int = 0,
):

    return SimpleNamespace(
        final_score=(
            final_score
        ),

        risk_level=(
            risk_level
        ),

        analysis_limited=(
            analysis_limited
        ),

        structural_score=(
            structural_score
        ),

        text_score=(
            text_score
        ),

        url_score=(
            url_score
        ),

        text_heuristic_score=(
            text_heuristic_score
        ),

        text_nlp_score=(
            text_nlp_score
        ),

        text_nlp_status=(
            text_nlp_status
        ),

        text_nlp_phishing_probability=(
            text_nlp_phishing_probability
        ),

        has_javascript=(
            has_javascript
        ),

        has_open_action=(
            has_open_action
        ),

        has_additional_actions=(
            has_additional_actions
        ),

        has_launch_action=(
            has_launch_action
        ),

        embedded_file_count=(
            embedded_file_count
        ),
    )


def reason_codes(
    decision,
) -> set[str]:

    return {
        item["code"]
        for item
        in decision.reasons
    }


def test_low_clean_pdf_does_not_trigger_deep() -> None:

    source = make_source(
        final_score=10,
        risk_level="low",

        text_score=10,

        text_nlp_score=10,

        text_nlp_phishing_probability=(
            0.10
        ),
    )

    decision = (
        evaluate_automatic_deep_policy(
            source
        )
    )

    assert (
        decision.trigger
        is False
    )

    assert (
        decision.reasons
        == []
    )


def test_medium_ambiguous_pdf_triggers_deep() -> None:

    source = make_source(
        final_score=40,
        risk_level="medium",

        text_score=40,

        text_heuristic_score=10,

        text_nlp_score=40,

        text_nlp_phishing_probability=(
            0.55
        ),
    )

    decision = (
        evaluate_automatic_deep_policy(
            source
        )
    )

    assert (
        decision.trigger
        is True
    )

    codes = reason_codes(
        decision
    )

    assert (
        "medium_fast_risk"
        in codes
    )

    assert (
        "nlp_uncertainty"
        in codes
    )


def test_high_text_driven_pdf_triggers_deep() -> None:

    source = make_source(
        final_score=82,
        risk_level="high",

        structural_score=0,

        text_score=82,

        url_score=0,

        text_heuristic_score=10,

        text_nlp_score=82,

        text_nlp_phishing_probability=(
            0.86
        ),
    )

    decision = (
        evaluate_automatic_deep_policy(
            source
        )
    )

    assert (
        decision.trigger
        is True
    )

    assert (
        "text_driven_high"
        in reason_codes(
            decision
        )
    )


def test_decisive_javascript_signal_does_not_trigger_deep() -> None:

    source = make_source(
        final_score=90,
        risk_level="high",

        structural_score=60,

        text_score=30,

        text_nlp_score=30,

        text_nlp_phishing_probability=(
            0.60
        ),

        has_javascript=True,
    )

    decision = (
        evaluate_automatic_deep_policy(
            source
        )
    )

    assert (
        decision.trigger
        is False
    )

    assert (
        decision.reasons
        == []
    )


def test_decisive_url_signal_does_not_trigger_deep() -> None:

    source = make_source(
        final_score=85,
        risk_level="high",

        structural_score=0,

        text_score=30,

        url_score=80,

        text_nlp_score=30,

        text_nlp_phishing_probability=(
            0.60
        ),
    )

    decision = (
        evaluate_automatic_deep_policy(
            source
        )
    )

    assert (
        decision.trigger
        is False
    )


def test_low_limited_pdf_does_not_automatically_trigger_deep() -> None:

    source = make_source(
        final_score=15,
        risk_level="low",

        analysis_limited=True,

        text_score=10,

        text_nlp_score=10,

        text_nlp_phishing_probability=(
            0.10
        ),
    )

    decision = (
        evaluate_automatic_deep_policy(
            source
        )
    )

    assert (
        decision.trigger
        is False
    )


def test_medium_limited_pdf_triggers_deep() -> None:

    source = make_source(
        final_score=45,
        risk_level="medium",

        analysis_limited=True,

        text_score=45,

        text_nlp_score=45,

        text_nlp_phishing_probability=(
            0.55
        ),
    )

    decision = (
        evaluate_automatic_deep_policy(
            source
        )
    )

    assert (
        decision.trigger
        is True
    )

    codes = reason_codes(
        decision
    )

    assert (
        "analysis_limited"
        in codes
    )

    assert (
        "medium_fast_risk"
        in codes
    )


def test_nlp_conflict_can_trigger_deep_for_medium_result() -> None:

    source = make_source(
        final_score=35,
        risk_level="medium",

        structural_score=30,

        text_score=30,

        url_score=0,

        text_heuristic_score=30,

        text_nlp_score=10,

        text_nlp_phishing_probability=(
            0.20
        ),
    )

    decision = (
        evaluate_automatic_deep_policy(
            source
        )
    )

    assert (
        decision.trigger
        is True
    )

    assert (
        "signal_conflict"
        in reason_codes(
            decision
        )
    )


def test_unavailable_nlp_does_not_force_low_pdf_into_auto_deep() -> None:

    source = make_source(
        final_score=20,
        risk_level="low",

        text_score=20,

        text_heuristic_score=20,

        text_nlp_score=0,

        text_nlp_status=(
            "unavailable"
        ),

        text_nlp_phishing_probability=(
            None
        ),
    )

    decision = (
        evaluate_automatic_deep_policy(
            source
        )
    )

    assert (
        decision.trigger
        is False
    )