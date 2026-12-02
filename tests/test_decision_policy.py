from __future__ import annotations

from app.services.decision_policy_service import (
    evaluate_decision_policy,
)


def test_low_fast_is_allowed() -> None:
    result = evaluate_decision_policy(
        fast_scores=[12],
    )

    assert result.decision == "allowed"

    assert (
        result.reasons[0]["code"]
        == "low_fast_risk"
    )


def test_medium_fast_requires_soc_review() -> None:
    result = evaluate_decision_policy(
        fast_scores=[40],
    )

    assert result.decision == "soc_review"

    assert (
        result.reasons[0]["code"]
        == "medium_fast_risk"
    )


def test_high_fast_without_deep_requires_action() -> None:
    result = evaluate_decision_policy(
        fast_scores=[75],
    )

    assert (
        result.decision
        == "action_required"
    )

    assert (
        result.reasons[0]["code"]
        == "high_fast_risk"
    )


def test_decisive_fast_signal_requires_action() -> None:
    result = evaluate_decision_policy(
        fast_scores=[67],
        decisive_fast_signal=True,
    )

    assert (
        result.decision
        == "action_required"
    )

    assert (
        result.reasons[0]["code"]
        == "decisive_fast_signal"
    )


def test_pending_deep_delays_decision() -> None:
    result = evaluate_decision_policy(
        fast_scores=[67],
        deep_triggered=True,
        deep_status="running",
    )

    assert result.decision is None

    assert (
        result.reasons[0]["code"]
        == "deep_pending"
    )


def test_uncertain_deep_requires_soc_review() -> None:
    result = evaluate_decision_policy(
        fast_scores=[
            12,
            67,
        ],
        deep_triggered=True,
        deep_status="completed",
        deep_decision="uncertain",
    )

    assert (
        result.decision
        == "soc_review"
    )

    assert (
        result.reasons[0]["code"]
        == "deep_uncertain"
    )


def test_phishing_deep_requires_action() -> None:
    result = evaluate_decision_policy(
        fast_scores=[48],
        deep_triggered=True,
        deep_status="completed",
        deep_decision="phishing",
    )

    assert (
        result.decision
        == "action_required"
    )

    assert (
        result.reasons[0]["code"]
        == "deep_phishing"
    )


def test_not_phishing_deep_does_not_cancel_medium_fast() -> None:
    result = evaluate_decision_policy(
        fast_scores=[45],
        deep_triggered=True,
        deep_status="completed",
        deep_decision="not_phishing",
    )

    assert (
        result.decision
        == "soc_review"
    )

    assert (
        result.reasons[0]["code"]
        == "fast_deep_conflict"
    )


def test_not_phishing_deep_with_low_fast_is_allowed() -> None:
    result = evaluate_decision_policy(
        fast_scores=[12],
        deep_triggered=True,
        deep_status="completed",
        deep_decision="not_phishing",
    )

    assert (
        result.decision
        == "allowed"
    )

    assert (
        result.reasons[0]["code"]
        == "low_fast_deep_not_phishing"
    )


def test_failed_deep_requires_soc_review() -> None:
    result = evaluate_decision_policy(
        fast_scores=[45],
        deep_triggered=True,
        deep_status="failed",
    )

    assert (
        result.decision
        == "soc_review"
    )

    assert (
        result.reasons[0]["code"]
        == "deep_failed"
    )


def test_processing_error_is_not_phishing_high() -> None:
    result = evaluate_decision_policy(
        fast_scores=[],
        processing_failed=True,
    )

    assert (
        result.decision
        == "soc_review"
    )

    assert (
        result.reasons[0]["code"]
        == "processing_error"
    )


def test_missing_fast_result_has_no_decision() -> None:
    result = evaluate_decision_policy(
        fast_scores=[],
    )

    assert result.decision is None

    assert (
        result.reasons[0]["code"]
        == "fast_result_missing"
    )