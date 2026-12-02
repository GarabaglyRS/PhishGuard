from __future__ import annotations

from types import SimpleNamespace

from app.services.automatic_deep_policy_service import (
    evaluate_automatic_deep_policy,
)
from app.services.decision_policy_service import (
    evaluate_decision_policy,
)
from app.services.risk_engine import (
    calculate_combined_url_risk,
    calculate_ml_risk_score,
)
from app.services.text_risk_engine import (
    calculate_combined_text_risk,
)


MODEL_THRESHOLD = 0.556632


def make_file_source(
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
        final_score=final_score,

        risk_level=risk_level,

        analysis_limited=(
            analysis_limited
        ),

        structural_score=(
            structural_score
        ),

        text_score=text_score,

        url_score=url_score,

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


# ============================================================
# URL / TEXT — GRACEFUL DEGRADATION
#
# Проверяем:
# отсутствие одного аналитического источника
# не превращается в доказательство безопасности.
# ============================================================


def test_url_risk_preserves_heuristic_when_ml_and_ti_are_missing() -> None:

    assert (
        calculate_combined_url_risk(
            heuristic_score=47,

            ml_probability=None,

            ml_threshold=None,

            threat_intelligence_score=None,
        )
        == 47
    )


def test_url_risk_preserves_strong_ti_when_ml_is_missing() -> None:

    assert (
        calculate_combined_url_risk(
            heuristic_score=5,

            ml_probability=None,

            ml_threshold=None,

            threat_intelligence_score=80,
        )
        == 80
    )


def test_text_risk_preserves_other_signals_when_nlp_is_missing() -> None:

    assert (
        calculate_combined_text_risk(
            text_score=35,

            nlp_score=None,

            url_score=0,
        )
        == 35
    )


# ============================================================
# ROBUSTNESS — НЕКОРРЕКТНЫЕ ЧИСЛОВЫЕ ВХОДЫ
# ============================================================


def test_ml_probability_is_clamped_below_zero() -> None:

    assert (
        calculate_ml_risk_score(
            ml_probability=-10.0,

            ml_threshold=(
                MODEL_THRESHOLD
            ),
        )
        == 0.0
    )


def test_ml_probability_is_clamped_above_one() -> None:

    assert (
        calculate_ml_risk_score(
            ml_probability=10.0,

            ml_threshold=(
                MODEL_THRESHOLD
            ),
        )
        == 100.0
    )


# ============================================================
# DECISION POLICY — FAULT INJECTION
# ============================================================


def test_processing_failure_goes_to_soc_review_not_action_required() -> None:

    result = (
        evaluate_decision_policy(
            fast_scores=[
                80
            ],

            processing_failed=True,
        )
    )

    assert (
        result.decision
        == "soc_review"
    )

    assert (
        result.reasons[0][
            "code"
        ]
        == "processing_error"
    )


def test_missing_fast_result_does_not_invent_decision() -> None:

    result = (
        evaluate_decision_policy(
            fast_scores=[],
        )
    )

    assert (
        result.decision
        is None
    )

    assert (
        result.reasons[0][
            "code"
        ]
        == "fast_result_missing"
    )


def test_running_deep_keeps_final_decision_pending() -> None:

    result = (
        evaluate_decision_policy(
            fast_scores=[
                45
            ],

            deep_triggered=True,

            deep_status="running",
        )
    )

    assert (
        result.decision
        is None
    )

    assert (
        result.reasons[0][
            "code"
        ]
        == "deep_pending"
    )


def test_failed_deep_goes_to_soc_review_not_action_required() -> None:

    result = (
        evaluate_decision_policy(
            fast_scores=[
                45
            ],

            deep_triggered=True,

            deep_status="failed",
        )
    )

    assert (
        result.decision
        == "soc_review"
    )

    assert (
        result.reasons[0][
            "code"
        ]
        == "deep_failed"
    )


def test_unknown_deep_state_goes_to_soc_review() -> None:

    result = (
        evaluate_decision_policy(
            fast_scores=[
                45
            ],

            deep_triggered=True,

            deep_status=(
                "unexpected_status"
            ),
        )
    )

    assert (
        result.decision
        == "soc_review"
    )

    assert (
        result.reasons[0][
            "code"
        ]
        == "deep_result_incomplete"
    )


# ============================================================
# FAST / DEEP CONSISTENCY
# ============================================================


def test_deep_phishing_can_escalate_low_fast() -> None:

    result = (
        evaluate_decision_policy(
            fast_scores=[
                10
            ],

            deep_triggered=True,

            deep_status="completed",

            deep_decision="phishing",
        )
    )

    assert (
        result.decision
        == "action_required"
    )

    assert (
        result.reasons[0][
            "code"
        ]
        == "deep_phishing"
    )


def test_deep_not_phishing_does_not_cancel_medium_fast() -> None:

    result = (
        evaluate_decision_policy(
            fast_scores=[
                25
            ],

            deep_triggered=True,

            deep_status="completed",

            deep_decision=(
                "not_phishing"
            ),
        )
    )

    assert (
        result.decision
        == "soc_review"
    )

    assert (
        result.reasons[0][
            "code"
        ]
        == "fast_deep_conflict"
    )


def test_deep_not_phishing_with_low_fast_is_allowed() -> None:

    result = (
        evaluate_decision_policy(
            fast_scores=[
                24
            ],

            deep_triggered=True,

            deep_status="completed",

            deep_decision=(
                "not_phishing"
            ),
        )
    )

    assert (
        result.decision
        == "allowed"
    )

    assert (
        result.reasons[0][
            "code"
        ]
        == (
            "low_fast_deep_not_phishing"
        )
    )


def test_decisive_fast_signal_requires_action_even_with_low_numeric_score() -> None:

    result = (
        evaluate_decision_policy(
            fast_scores=[
                10
            ],

            decisive_fast_signal=True,
        )
    )

    assert (
        result.decision
        == "action_required"
    )

    assert (
        result.reasons[0][
            "code"
        ]
        == "decisive_fast_signal"
    )


# ============================================================
# AUTOMATIC DEEP — DEGRADATION POLICY
# ============================================================


def test_auto_deep_triggers_when_fast_nlp_unavailable_on_medium_result() -> None:

    source = make_file_source(
        final_score=35,

        risk_level="medium",

        text_score=35,

        text_heuristic_score=35,

        text_nlp_score=0,

        text_nlp_status=(
            "unavailable"
        ),

        text_nlp_phishing_probability=None,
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

    assert any(
        item["code"]
        == "nlp_unavailable"

        for item
        in decision.reasons
    )


def test_auto_deep_does_not_trigger_for_low_analysis_limited_only() -> None:

    source = make_file_source(
        final_score=10,

        risk_level="low",

        analysis_limited=True,

        text_score=10,

        text_heuristic_score=10,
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


def test_auto_deep_triggers_for_limited_medium_result() -> None:

    source = make_file_source(
        final_score=30,

        risk_level="medium",

        analysis_limited=True,

        text_score=30,

        text_heuristic_score=30,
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

    assert any(
        item["code"]
        == "analysis_limited"

        for item
        in decision.reasons
    )


def test_auto_deep_skips_confirmation_for_decisive_url_signal() -> None:

    source = make_file_source(
        final_score=80,

        risk_level="high",

        url_score=80,

        text_score=70,

        text_nlp_score=70,

        text_nlp_phishing_probability=(
            0.70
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