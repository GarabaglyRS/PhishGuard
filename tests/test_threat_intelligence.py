from app.analyzers.url.analyzer import (
    analyze_url,
)
from app.analyzers.url.normalizer import (
    normalize_url,
)
from app.analyzers.url.threat_intelligence import (
    analyze_url_with_threat_intelligence,
)


def test_local_domain_indicator_matches() -> None:
    normalized = normalize_url(
        "https://phishing-example.test/login"
    )

    result = (
        analyze_url_with_threat_intelligence(
            normalized
        )
    )

    assert result.status == "available"
    assert result.matched is True
    assert result.risk_score == 100


def test_unknown_domain_has_no_match() -> None:
    normalized = normalize_url(
        "https://example.com"
    )

    result = (
        analyze_url_with_threat_intelligence(
            normalized
        )
    )

    assert result.status == "available"
    assert result.matched is False
    assert result.risk_score is None


def test_ti_match_sets_high_final_risk() -> None:
    result = analyze_url(
        "https://phishing-example.test/login"
    )

    assert (
        result.threat_intelligence.matched
        is True
    )

    assert result.score == 100
    assert result.risk_level == "high"
    assert result.trust_adjustment == 0