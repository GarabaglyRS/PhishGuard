from app.services.file_risk_engine import (
    calculate_file_risk,
)


def test_zero_signals_produce_zero() -> None:
    score = calculate_file_risk(
        structural_score=0,
        text_score=0,
        url_score=0,
    )

    assert score == 0


def test_high_structure_signal_remains_high() -> None:
    score = calculate_file_risk(
        structural_score=70,
        text_score=0,
        url_score=0,
    )

    assert score == 70


def test_two_medium_signals_do_not_create_high() -> None:
    score = calculate_file_risk(
        structural_score=40,
        text_score=45,
        url_score=0,
    )

    assert score == 50


def test_two_high_signals_strengthen_result() -> None:
    score = calculate_file_risk(
        structural_score=70,
        text_score=0,
        url_score=80,
    )

    assert score == 95