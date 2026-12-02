from app.services.email_risk_engine import (
    calculate_email_risk,
)


def test_two_medium_signals_do_not_create_high_risk() -> None:
    score = calculate_email_risk(
        header_score=0,
        text_score=55,
        url_score=52,
        attachment_score=0,
    )

    assert score == 59


def test_single_high_signal_remains_high() -> None:
    score = calculate_email_risk(
        header_score=0,
        text_score=0,
        url_score=80,
        attachment_score=0,
    )

    assert score == 80


def test_two_high_signals_strengthen_result() -> None:
    score = calculate_email_risk(
        header_score=65,
        text_score=0,
        url_score=80,
        attachment_score=0,
    )

    assert score == 95


def test_no_signals_produce_zero() -> None:
    score = calculate_email_risk(
        header_score=0,
        text_score=0,
        url_score=0,
        attachment_score=0,
    )

    assert score == 0