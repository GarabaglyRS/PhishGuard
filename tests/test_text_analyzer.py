import pytest

from app.analyzers.text.analyzer import (
    TextAnalysisError,
    analyze_text,
)
from app.analyzers.text.url_extractor import (
    extract_urls_from_text,
)


def get_text_evidence_codes(
    result,
) -> set[str]:
    return {
        item.code
        for item in result.evidence
    }


def test_benign_message_has_low_risk() -> None:
    result = analyze_text(
        (
            "Здравствуйте. Напоминаю, что встреча "
            "по проекту состоится завтра в 11:00."
        )
    )

    assert result.text_score < 25
    assert result.score < 25
    assert result.risk_level == "low"


def test_urgent_credential_request_is_high_risk() -> None:
    result = analyze_text(
        (
            "Срочно! Ваша учётная запись будет "
            "заблокирована. Немедленно сообщите "
            "код из СМС службе безопасности."
        )
    )

    evidence_codes = (
        get_text_evidence_codes(
            result
        )
    )

    assert (
        "TEXT_URGENCY_IMMEDIATE"
        in evidence_codes
    )

    assert (
        "TEXT_THREAT_ACCOUNT"
        in evidence_codes
    )

    assert (
        "TEXT_AUTHORITY_SECURITY"
        in evidence_codes
    )

    assert (
        "TEXT_CREDENTIALS_PASSWORD_OR_CODE"
        in evidence_codes
    )

    assert result.score >= 60
    assert result.risk_level == "high"


def test_suspicious_url_is_extracted_and_analyzed() -> None:
    result = analyze_text(
        (
            "Перейдите по ссылке "
            "https://g00gle.com/login "
            "и подтвердите данные."
        )
    )

    assert result.extracted_url_count == 1
    assert len(result.urls) == 1

    assert (
        result.urls[0].hostname
        == "g00gle.com"
    )

    assert result.urls[0].score >= 45

    assert (
        result.score
        >= result.urls[0].score
    )


def test_plain_brand_word_is_not_url() -> None:
    result = analyze_text(
        (
            "Мы обсуждали сервис Google "
            "на сегодняшней встрече."
        )
    )

    assert result.extracted_url_count == 0
    assert result.urls == []


def test_duplicate_urls_are_removed() -> None:
    urls = extract_urls_from_text(
        (
            "Проверьте https://example.com "
            "и ещё раз https://example.com."
        )
    )

    assert len(urls) == 1


def test_full_url_and_domain_are_extracted() -> None:
    urls = extract_urls_from_text(
        (
            "Первый адрес: https://example.com/login. "
            "Второй адрес: g00gle.com."
        )
    )

    assert len(urls) == 2


def test_empty_text_is_rejected() -> None:
    with pytest.raises(
        TextAnalysisError
    ):
        analyze_text(
            "   "
        )


def test_category_score_is_limited() -> None:
    result = analyze_text(
        (
            "Срочно, немедленно, прямо сейчас, "
            "без промедления, urgent, ASAP."
        )
    )

    assert result.text_score <= 20