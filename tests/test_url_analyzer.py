import pytest

from app.analyzers.url.analyzer import (
    analyze_url,
)
from app.analyzers.url.normalizer import (
    UrlNormalizationError,
    normalize_url,
)


def test_default_https_is_added() -> None:
    result = normalize_url(
        "example.com"
    )

    assert result.scheme == "https"

    assert (
        result.normalized_url
        == "https://example.com/"
    )

    assert result.used_default_scheme is True


def test_safe_url_has_low_risk() -> None:
    result = analyze_url(
        "https://example.com"
    )

    # Эвристики не обнаруживают угроз.
    assert result.heuristic_score < 25

    # После умеренного ML-сигнала общий
    # результат также должен остаться низким.
    assert result.score < 25
    assert result.risk_level == "low"


def test_userinfo_is_detected() -> None:
    result = analyze_url(
        "http://google.com@phishing.example"
    )

    evidence_codes = {
        item.code
        for item in result.evidence
    }

    assert (
        "URL_USERINFO_PRESENT"
        in evidence_codes
    )


def test_private_ip_has_high_risk() -> None:
    result = analyze_url(
        "http://192.168.1.1/admin"
    )

    evidence_codes = {
        item.code
        for item in result.evidence
    }

    assert "URL_IP_AS_HOST" in evidence_codes
    assert "URL_PRIVATE_IP" in evidence_codes
    assert result.risk_level == "high"


def test_ftp_is_rejected() -> None:
    with pytest.raises(
        UrlNormalizationError
    ):
        normalize_url(
            "ftp://example.com/file.txt"
        )


def test_spaces_are_rejected() -> None:
    with pytest.raises(
        UrlNormalizationError
    ):
        normalize_url(
            "https://example.com/test page"
        )

def get_evidence_codes(
    result,
) -> set[str]:
    """
    Возвращает множество кодов
    обнаруженных признаков.
    """

    return {
        item.code
        for item in result.evidence
    }


def test_leetspeak_brand_is_detected() -> None:
    result = analyze_url(
        "https://g00gle.com"
    )

    evidence_codes = get_evidence_codes(
        result
    )

    assert (
        "URL_BRAND_LEETSPEAK"
        in evidence_codes
    )

    assert result.score >= 45
    assert result.risk_level == "medium"


def test_leetspeak_with_login_is_high_risk() -> None:
    result = analyze_url(
        "http://g00gle.com/login"
    )

    evidence_codes = get_evidence_codes(
        result
    )

    assert (
        "URL_BRAND_LEETSPEAK"
        in evidence_codes
    )

    assert (
        "URL_SUSPICIOUS_KEYWORDS"
        in evidence_codes
    )

    assert result.risk_level == "high"


def test_single_character_typo_is_detected() -> None:
    result = analyze_url(
        "https://paypai.com"
    )

    evidence_codes = get_evidence_codes(
        result
    )

    assert (
        "URL_BRAND_TYPO"
        in evidence_codes
    )


def test_transposed_letters_are_detected() -> None:
    result = analyze_url(
        "https://googel.com"
    )

    evidence_codes = get_evidence_codes(
        result
    )

    assert (
        "URL_BRAND_TYPO"
        in evidence_codes
    )


def test_brand_token_is_detected() -> None:
    result = analyze_url(
        "https://google-security-login.com"
    )

    evidence_codes = get_evidence_codes(
        result
    )

    assert (
        "URL_BRAND_TOKEN"
        in evidence_codes
    )


def test_official_domain_in_subdomain_is_detected() -> None:
    result = analyze_url(
        "https://google.com.phishing.example"
    )

    evidence_codes = get_evidence_codes(
        result
    )

    assert (
        "URL_BRAND_IN_SUBDOMAIN"
        in evidence_codes
    )


def test_official_brand_domain_is_not_flagged() -> None:
    result = analyze_url(
        "https://google.com"
    )

    evidence_codes = get_evidence_codes(
        result
    )

    brand_codes = {
        code
        for code in evidence_codes
        if code.startswith(
            "URL_BRAND_"
        )
    }

    assert brand_codes == set()


def test_brand_in_path_is_not_domain_impersonation() -> None:
    result = analyze_url(
        "https://example.com/google/login"
    )

    evidence_codes = get_evidence_codes(
        result
    )

    brand_codes = {
        code
        for code in evidence_codes
        if code.startswith(
            "URL_BRAND_"
        )
    }

    assert brand_codes == set()

def test_public_whitelist_is_applied() -> None:
    result = analyze_url(
        "http://google.com:8080/login"
    )

    evidence_codes = get_evidence_codes(
        result
    )

    assert "URL_HTTP_SCHEME" in evidence_codes

    assert (
        "URL_UNUSUAL_PORT"
        in evidence_codes
    )

    assert (
        "URL_SUSPICIOUS_KEYWORDS"
        in evidence_codes
    )

    # Старые 25 баллов относятся
    # именно к эвристикам.
    assert result.heuristic_score == 25

    # score_before_trust теперь включает ML.
    assert (
        result.score_before_trust
        >= result.heuristic_score
    )

    assert result.trust_adjustment == -10

    assert result.score == max(
        0,
        result.score_before_trust
        + result.trust_adjustment,
    )

    assert len(
        result.trust_signals
    ) == 1

    assert (
        result.trust_signals[0].code
        == "URL_PUBLIC_WHITELIST"
    )

def test_whitelist_does_not_skip_analysis() -> None:
    result = analyze_url(
        "http://user:password@google.com"
    )

    evidence_codes = get_evidence_codes(
        result
    )

    assert (
        "URL_USERINFO_PRESENT"
        in evidence_codes
    )

    assert (
        "URL_HTTP_SCHEME"
        in evidence_codes
    )

    # Эвристическая сумма остаётся прежней.
    assert result.heuristic_score == 40

    # ML может увеличить риск,
    # но whitelist не отменяет признаки.
    assert (
        result.score_before_trust
        >= result.heuristic_score
    )

    # Из-за high-признака применяется
    # максимум пять баллов доверия.
    assert result.trust_adjustment == -5

    assert result.score == (
        result.score_before_trust - 5
    )

def test_unknown_domain_has_no_trust_signal() -> None:
    result = analyze_url(
        "https://unknown-example-domain.test"
    )

    assert result.trust_adjustment == 0
    assert result.trust_signals == []


def test_whitelist_cannot_make_score_negative() -> None:
    result = analyze_url(
        "https://google.com"
    )

    assert result.heuristic_score == 0

    assert len(
        result.trust_signals
    ) == 1

    # Публичный whitelist может применить
    # не более десяти баллов снижения.
    expected_adjustment = -min(
        10,
        result.score_before_trust,
    )

    assert (
        result.trust_adjustment
        == expected_adjustment
    )

    assert result.score == max(
        0,
        result.score_before_trust
        + result.trust_adjustment,
    )

    assert result.score >= 0
    assert result.score < 25
    assert result.risk_level == "low"

def test_single_word_is_rejected() -> None:
    with pytest.raises(
        UrlNormalizationError
    ):
        normalize_url(
            "привет"
        )


def test_brand_name_without_domain_is_rejected() -> None:
    with pytest.raises(
        UrlNormalizationError
    ):
        normalize_url(
            "google"
        )


def test_domain_without_scheme_is_accepted() -> None:
    result = normalize_url(
        "example.com"
    )

    assert result.used_default_scheme is True

    assert (
        result.normalized_url
        == "https://example.com/"
    )


def test_text_with_url_is_rejected_in_url_form() -> None:
    with pytest.raises(
        UrlNormalizationError
    ):
        normalize_url(
            "Проверь https://example.com"
        )


def test_explicit_local_hostname_is_accepted() -> None:
    result = analyze_url(
        "http://intranet"
    )

    evidence_codes = get_evidence_codes(
        result
    )

    assert (
        "URL_SINGLE_LABEL_HOST"
        in evidence_codes
    )


def test_unicode_domain_has_two_forms() -> None:
    result = normalize_url(
        "https://пример.рф"
    )

    assert result.is_internationalized is True

    assert (
        result.unicode_hostname
        == "пример.рф"
    )

    assert "xn--" in result.hostname

    assert result.scripts == [
        "CYRILLIC"
    ]


def test_mixed_scripts_are_detected() -> None:
    # Вторая буква — кириллическая «а».
    result = analyze_url(
        "https://fаcebook.com"
    )

    evidence_codes = get_evidence_codes(
        result
    )

    assert (
        "URL_BRAND_HOMOGLYPH"
        in evidence_codes
    )

    # Отдельные 35 баллов за mixed scripts
    # не начисляются второй раз.
    assert (
        "URL_MIXED_SCRIPTS"
        not in evidence_codes
    )


def test_facebook_leetspeak_is_detected() -> None:
    result = analyze_url(
        "https://faceb00k.com"
    )

    evidence_codes = get_evidence_codes(
        result
    )

    assert (
        "URL_BRAND_LEETSPEAK"
        in evidence_codes
    )

    assert result.score >= 45


def test_facebook_typo_is_detected() -> None:
    result = analyze_url(
        "https://facebok.com"
    )

    evidence_codes = get_evidence_codes(
        result
    )

    assert (
        "URL_BRAND_TYPO"
        in evidence_codes
    )


def test_official_facebook_is_not_impersonation() -> None:
    result = analyze_url(
        "https://facebook.com"
    )

    evidence_codes = get_evidence_codes(
        result
    )

    impersonation_codes = {
        code
        for code in evidence_codes
        if (
            code.startswith(
                "URL_BRAND_"
            )
            or code.startswith(
                "URL_PROTECTED_DOMAIN_"
            )
        )
    }

    assert impersonation_codes == set()


def test_protected_domain_in_subdomain() -> None:
    result = analyze_url(
        "https://facebook.com.login.example"
    )

    evidence_codes = get_evidence_codes(
        result
    )

    assert (
        "URL_BRAND_IN_SUBDOMAIN"
        in evidence_codes
    )