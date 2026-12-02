from app.services.risk_engine import (
    calculate_combined_url_risk,
    calculate_ml_risk_score,
)


MODEL_THRESHOLD = 0.556632


def test_ml_unavailable_keeps_heuristic_score() -> None:
    result = calculate_combined_url_risk(
        heuristic_score=45,
        ml_probability=None,
        ml_threshold=None,
    )

    assert result == 45


def test_probability_below_threshold_adds_no_ml_risk() -> None:
    ml_score = calculate_ml_risk_score(
        ml_probability=0.40,
        ml_threshold=MODEL_THRESHOLD,
    )

    assert ml_score == 0


def test_small_threshold_excess_has_limited_effect() -> None:
    result = calculate_combined_url_risk(
        heuristic_score=0,
        ml_probability=0.68,
        ml_threshold=MODEL_THRESHOLD,
    )

    assert 0 < result < 25


def test_very_high_ml_probability_can_raise_risk() -> None:
    result = calculate_combined_url_risk(
        heuristic_score=10,
        ml_probability=0.99,
        ml_threshold=MODEL_THRESHOLD,
    )

    assert result >= 60


def test_ml_cannot_lower_explicit_rule_score() -> None:
    result = calculate_combined_url_risk(
        heuristic_score=60,
        ml_probability=0.05,
        ml_threshold=MODEL_THRESHOLD,
    )

    assert result == 60


def test_combined_score_is_limited_to_100() -> None:
    result = calculate_combined_url_risk(
        heuristic_score=100,
        ml_probability=1.0,
        ml_threshold=MODEL_THRESHOLD,
    )

    assert result == 100