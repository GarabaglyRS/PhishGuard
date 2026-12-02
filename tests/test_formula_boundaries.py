from __future__ import annotations

from copy import deepcopy
from types import SimpleNamespace

import pytest

from app.intake.schemas import (
    NormalizedMessengerEvent,
    parse_normalized_event,
)
from app.services.automatic_deep_policy_service import (
    evaluate_automatic_deep_policy,
)
from app.services.decision_policy_service import (
    evaluate_decision_policy,
)
from app.services.deep_document_risk_engine import (
    aggregate_deep_fragment_probabilities,
    calculate_weighted_top_probability,
)
from app.services.email_risk_engine import (
    calculate_email_risk,
)
from app.services.file_risk_engine import (
    calculate_file_risk,
)
from app.services.messenger_routing_service import (
    ROUTING_FULL_ANALYSIS_THRESHOLD,
    evaluate_messenger_routing,
)
from app.services.risk_engine import (
    calculate_combined_url_risk,
    calculate_ml_risk_score,
)
from app.services.text_risk_engine import (
    calculate_combined_text_risk,
    calculate_nlp_risk_score,
)


MODEL_THRESHOLD = 0.556632


BASE_MESSENGER_EVENT = {
    "schema_version": "1.0",
    "event_id": (
        "a1111111-1111-4111-"
        "8111-111111111111"
    ),
    "channel": "corporate_messenger",
    "source_system": "boundary_audit",
    "event_type": "message",
    "occurred_at": (
        "2026-10-06T12:00:00+03:00"
    ),
    "sender": {
        "id": "employee-1",
        "is_external": False,
    },
    "recipients": [
        {
            "id": "employee-2",
        }
    ],
    "context": {
        "conversation_id": (
            "boundary-chat"
        ),
        "previous_interaction_count": 10,
        "days_since_last_interaction": 1,
        "is_group_chat": False,
    },
    "payload": {
        "format": "text",
        "text": (
            "Обычное рабочее сообщение."
        ),
    },
    "artifacts": [],
}


def parse_messenger_event(
    data: dict,
) -> NormalizedMessengerEvent:

    event = parse_normalized_event(
        data
    )

    assert isinstance(
        event,
        NormalizedMessengerEvent,
    )

    return event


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
# URL ML
# ============================================================


def test_url_ml_threshold_is_zero_at_exact_boundary() -> None:

    assert (
        calculate_ml_risk_score(
            ml_probability=(
                MODEL_THRESHOLD
            ),

            ml_threshold=(
                MODEL_THRESHOLD
            ),
        )
        == 0.0
    )


def test_url_ml_just_above_threshold_becomes_positive() -> None:

    assert (
        calculate_ml_risk_score(
            ml_probability=(
                MODEL_THRESHOLD
                + 0.000001
            ),

            ml_threshold=(
                MODEL_THRESHOLD
            ),
        )
        > 0.0
    )


def test_url_ml_probability_one_maps_to_100() -> None:

    assert (
        calculate_ml_risk_score(
            ml_probability=1.0,

            ml_threshold=(
                MODEL_THRESHOLD
            ),
        )
        == pytest.approx(
            100.0
        )
    )


def test_url_missing_optional_sources_do_not_mean_zero_risk() -> None:

    assert (
        calculate_combined_url_risk(
            heuristic_score=47,

            ml_probability=None,

            ml_threshold=None,

            threat_intelligence_score=None,
        )
        == 47
    )


# ============================================================
# NLP CALIBRATION
# ============================================================


@pytest.mark.parametrize(
    (
        "probability",
        "expected_risk",
    ),
    [
        (
            0.00,
            0,
        ),
        (
            0.35,
            0,
        ),
        (
            0.50,
            20,
        ),
        (
            0.65,
            50,
        ),
        (
            0.80,
            75,
        ),
        (
            1.00,
            100,
        ),
    ],
)
def test_nlp_calibration_control_points(
    probability: float,
    expected_risk: int,
) -> None:

    assert (
        calculate_nlp_risk_score(
            phishing_probability=(
                probability
            ),
        )
        == expected_risk
    )


def test_nlp_calibration_is_monotonic() -> None:

    probabilities = [
        value / 100
        for value
        in range(
            0,
            101,
        )
    ]

    risks = [
        calculate_nlp_risk_score(
            phishing_probability=(
                value
            ),
        )
        for value
        in probabilities
    ]

    assert (
        risks
        == sorted(
            risks
        )
    )


# ============================================================
# TEXT RISK ENGINE
# ============================================================


def test_text_one_medium_signal_has_no_confirmation_bonus() -> None:

    assert (
        calculate_combined_text_risk(
            text_score=25,

            nlp_score=0,

            url_score=0,
        )
        == 25
    )


def test_text_two_medium_signals_receive_ten_point_bonus() -> None:

    assert (
        calculate_combined_text_risk(
            text_score=25,

            nlp_score=25,

            url_score=0,
        )
        == 35
    )


def test_text_one_high_and_one_medium_receive_medium_confirmation_bonus() -> None:

    assert (
        calculate_combined_text_risk(
            text_score=60,

            nlp_score=25,

            url_score=0,
        )
        == 70
    )


def test_text_two_high_signals_receive_fifteen_point_bonus() -> None:

    assert (
        calculate_combined_text_risk(
            text_score=60,

            nlp_score=60,

            url_score=0,
        )
        == 75
    )


def test_text_missing_nlp_does_not_behave_as_negative_evidence() -> None:

    assert (
        calculate_combined_text_risk(
            text_score=45,

            nlp_score=None,

            url_score=0,
        )
        == 45
    )


# ============================================================
# EMAIL RISK ENGINE
# ============================================================


def test_email_second_signal_39_does_not_add_high_confirmation_bonus() -> None:

    assert (
        calculate_email_risk(
            header_score=60,

            text_score=39,

            url_score=0,

            attachment_score=0,
        )
        == 60
    )


def test_email_second_signal_40_adds_ten_point_bonus() -> None:

    assert (
        calculate_email_risk(
            header_score=60,

            text_score=40,

            url_score=0,

            attachment_score=0,
        )
        == 70
    )


def test_email_two_medium_signals_add_five_but_not_high() -> None:

    assert (
        calculate_email_risk(
            header_score=25,

            text_score=25,

            url_score=0,

            attachment_score=0,
        )
        == 30
    )


def test_email_three_medium_signals_add_ten_but_are_capped_below_high() -> None:

    assert (
        calculate_email_risk(
            header_score=59,

            text_score=25,

            url_score=25,

            attachment_score=0,
        )
        == 59
    )


# ============================================================
# FILE FAST RISK ENGINE
# ============================================================


def test_file_second_signal_39_does_not_add_high_confirmation_bonus() -> None:

    assert (
        calculate_file_risk(
            structural_score=60,

            text_score=39,

            url_score=0,
        )
        == 60
    )


def test_file_second_signal_40_adds_ten_point_bonus() -> None:

    assert (
        calculate_file_risk(
            structural_score=60,

            text_score=40,

            url_score=0,
        )
        == 70
    )


def test_file_two_medium_signals_add_five_points() -> None:

    assert (
        calculate_file_risk(
            structural_score=25,

            text_score=25,

            url_score=0,
        )
        == 30
    )


def test_file_medium_only_combination_cannot_create_high() -> None:

    assert (
        calculate_file_risk(
            structural_score=59,

            text_score=59,

            url_score=0,
        )
        == 59
    )


# ============================================================
# DEEP AGGREGATION
# ============================================================


def test_deep_two_fragment_weights_are_renormalized() -> None:

    result = (
        calculate_weighted_top_probability(
            [
                0.80,
                0.60,
            ]
        )
    )

    expected = (
        (
            0.50 * 0.80
        )
        + (
            0.30 * 0.60
        )
    ) / 0.80

    assert (
        result
        == pytest.approx(
            expected
        )
    )


def test_deep_fourth_fragment_does_not_change_top3_probability() -> None:

    first = (
        calculate_weighted_top_probability(
            [
                0.90,
                0.70,
                0.50,
            ]
        )
    )

    second = (
        calculate_weighted_top_probability(
            [
                0.90,
                0.70,
                0.50,
                0.10,
            ]
        )
    )

    assert (
        second
        == pytest.approx(
            first
        )
    )


@pytest.mark.parametrize(
    (
        "probabilities",
        "expected_decision",
    ),
    [
        (
            [0.4499],
            "not_phishing",
        ),
        (
            [0.45],
            "uncertain",
        ),
        (
            [0.5999],
            "uncertain",
        ),
        (
            [0.60],
            "uncertain",
        ),
        (
            [
                0.60,
                0.60,
            ],
            "phishing",
        ),
        (
            [0.7999],
            "uncertain",
        ),
        (
            [0.80],
            "phishing",
        ),
    ],
)
def test_deep_decision_exact_boundaries(
    probabilities: list[float],
    expected_decision: str,
) -> None:

    result = (
        aggregate_deep_fragment_probabilities(
            probabilities,

            phishing_threshold=0.60,

            strong_fragment_threshold=0.80,
        )
    )

    assert (
        result.decision
        == expected_decision
    )


# ============================================================
# MESSENGER ROUTING
# ============================================================


def test_routing_score_25_is_still_filtered() -> None:

    data = deepcopy(
        BASE_MESSENGER_EVENT
    )

    data["event_id"] = (
        "a2222222-2222-4222-"
        "8222-222222222222"
    )

    data["context"][
        "days_since_last_interaction"
    ] = 30

    data["payload"]["text"] = (
        "Срочно подтвердите "
        "получение документа."
    )

    result = (
        evaluate_messenger_routing(
            parse_messenger_event(
                data
            )
        )
    )

    assert (
        ROUTING_FULL_ANALYSIS_THRESHOLD
        == 30
    )

    assert (
        result.score
        == 25
    )

    assert (
        result.routing_status
        == "filtered"
    )


def test_routing_score_30_starts_full_analysis() -> None:

    data = deepcopy(
        BASE_MESSENGER_EVENT
    )

    data["event_id"] = (
        "a3333333-3333-4333-"
        "8333-333333333333"
    )

    data["payload"]["text"] = (
        "Срочно нужна оплата "
        "по счету."
    )

    result = (
        evaluate_messenger_routing(
            parse_messenger_event(
                data
            )
        )
    )

    assert (
        result.score
        == 30
    )

    assert (
        result.routing_status
        == "analysis_required"
    )

    assert (
        result.requires_full_analysis
        is True
    )


def test_routing_score_is_capped_at_100() -> None:

    data = deepcopy(
        BASE_MESSENGER_EVENT
    )

    data["event_id"] = (
        "a4444444-4444-4444-"
        "8444-444444444444"
    )

    data["sender"][
        "is_external"
    ] = True

    data["context"][
        "previous_interaction_count"
    ] = 0

    data["context"][
        "days_since_last_interaction"
    ] = None

    data["payload"]["text"] = (
        "Срочно оплатите счет "
        "и войдите в аккаунт: "
        "https://example.test/login"
    )

    data["artifacts"] = [
        {
            "artifact_id": (
                "a5555555-5555-4555-"
                "8555-555555555555"
            ),

            "type": "pdf",

            "ref": (
                "collector://files/"
                "document.pdf"
            ),

            "filename": (
                "document.pdf"
            ),

            "content_type": (
                "application/pdf"
            ),

            "sha256": (
                "0" * 64
            ),

            "size_bytes": 10,
        }
    ]

    result = (
        evaluate_messenger_routing(
            parse_messenger_event(
                data
            )
        )
    )

    assert (
        result.score
        == 100
    )

    assert (
        result.routing_status
        == "analysis_required"
    )


# ============================================================
# AUTOMATIC DEEP POLICY
# ============================================================


def test_auto_deep_structural_59_is_not_yet_decisive() -> None:

    source = make_file_source(
        final_score=70,

        risk_level="high",

        structural_score=59,

        text_score=70,

        url_score=0,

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
        is True
    )


def test_auto_deep_structural_60_is_decisive_and_skips_confirmation() -> None:

    source = make_file_source(
        final_score=70,

        risk_level="high",

        structural_score=60,

        text_score=70,

        url_score=0,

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


# ============================================================
# FINAL DECISION POLICY
# ============================================================


@pytest.mark.parametrize(
    (
        "fast_score",
        "expected_decision",
    ),
    [
        (
            24,
            "allowed",
        ),
        (
            25,
            "soc_review",
        ),
        (
            59,
            "soc_review",
        ),
        (
            60,
            "action_required",
        ),
    ],
)
def test_decision_policy_fast_boundaries(
    fast_score: int,
    expected_decision: str,
) -> None:

    result = (
        evaluate_decision_policy(
            fast_scores=[
                fast_score
            ],
        )
    )

    assert (
        result.decision
        == expected_decision
    )


def test_decision_policy_deep_not_phishing_does_not_cancel_medium_boundary() -> None:

    result = (
        evaluate_decision_policy(
            fast_scores=[
                25
            ],

            deep_triggered=True,

            deep_status="completed",

            deep_decision="not_phishing",
        )
    )

    assert (
        result.decision
        == "soc_review"
    )


def test_decision_policy_deep_not_phishing_can_confirm_low_boundary() -> None:

    result = (
        evaluate_decision_policy(
            fast_scores=[
                24
            ],

            deep_triggered=True,

            deep_status="completed",

            deep_decision="not_phishing",
        )
    )

    assert (
        result.decision
        == "allowed"
    )