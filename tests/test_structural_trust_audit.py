from __future__ import annotations

import io
import zipfile

from types import SimpleNamespace

import pytest

from app.analyzers.file.inspector import (
    inspect_file,
)
from app.analyzers.file.ooxml_analyzer import (
    _build_structure_evidence,
)
from app.analyzers.file.pdf_rules import (
    evaluate_pdf_structure,
)
from app.analyzers.file.pdf_schemas import (
    ParsedPdfContent,
)
from app.analyzers.url import (
    analyzer as url_analyzer,
)
from app.analyzers.url.trust_lists import (
    TrustMatch,
)
from app.services.email_risk_engine import (
    calculate_email_risk,
)
from app.services.file_risk_engine import (
    calculate_file_risk,
)
from app.services.risk_engine import (
    calculate_combined_url_risk,
    calculate_ml_risk_score,
)
from app.services.text_risk_engine import (
    calculate_combined_text_risk,
)


MODEL_THRESHOLD = 0.556632


# ============================================================
# HELPERS
# ============================================================


def make_trust_match(
    *,
    adjustment: int,
    level: str,
) -> TrustMatch:

    return TrustMatch(
        code="TEST_TRUST",

        title="Test trust",

        description=(
            "Synthetic trust signal "
            "for formula audit."
        ),

        level=level,

        source="test",

        suggested_adjustment=(
            adjustment
        ),
    )


def make_parsed_pdf(
    *,
    has_javascript: bool = False,

    has_launch_action: bool = False,

    has_additional_actions: bool = False,

    embedded_file_count: int = 0,
) -> ParsedPdfContent:

    return ParsedPdfContent(
        page_count=1,

        extracted_text="",

        extracted_text_length=0,

        text_truncated=False,

        pages_with_text=0,

        text_extraction_error_count=0,

        has_extractable_text=False,

        encrypted=False,

        has_javascript=(
            has_javascript
        ),

        has_open_action=False,

        has_additional_actions=(
            has_additional_actions
        ),

        has_launch_action=(
            has_launch_action
        ),

        embedded_file_count=(
            embedded_file_count
        ),

        annotation_urls=[],
    )


def build_docx(
    *,
    include_macro: bool = False,
) -> bytes:

    buffer = io.BytesIO()

    with zipfile.ZipFile(
        buffer,
        mode="w",
        compression=(
            zipfile.ZIP_DEFLATED
        ),
    ) as archive:

        archive.writestr(
            "[Content_Types].xml",
            "<Types/>",
        )

        archive.writestr(
            "word/document.xml",
            "<document/>",
        )

        if include_macro:

            archive.writestr(
                "word/vbaProject.bin",
                b"test macro",
            )

    return buffer.getvalue()


def make_parsed_ooxml(
    **changes,
):

    values = {
        "document_type":
            "docx",

        "embedded_object_count":
            0,

        "external_non_http_relationship_count":
            0,

        "external_link_count":
            0,

        "hidden_sheet_count":
            0,
    }

    values.update(
        changes
    )

    return SimpleNamespace(
        **values
    )


# ============================================================
# TRUST POLICY
#
# Method:
# Decision Table Testing +
# Equivalence Partitioning
# ============================================================


def test_corporate_whitelist_applies_minus_20_without_strong_signal(
    monkeypatch,
) -> None:

    monkeypatch.setattr(
        url_analyzer,
        "find_trust_match",
        lambda _: make_trust_match(
            adjustment=-20,
            level="corporate",
        ),
    )

    signal = (
        url_analyzer
        .calculate_trust_signal(
            score_before_trust=50,

            has_high_severity_evidence=False,

            normalized_url=object(),
        )
    )

    assert signal is not None

    assert (
        signal.base_adjustment
        == -20
    )

    assert (
        signal.applied_adjustment
        == -20
    )


def test_public_whitelist_applies_minus_10_without_strong_signal(
    monkeypatch,
) -> None:

    monkeypatch.setattr(
        url_analyzer,
        "find_trust_match",
        lambda _: make_trust_match(
            adjustment=-10,
            level="public",
        ),
    )

    signal = (
        url_analyzer
        .calculate_trust_signal(
            score_before_trust=50,

            has_high_severity_evidence=False,

            normalized_url=object(),
        )
    )

    assert signal is not None

    assert (
        signal.applied_adjustment
        == -10
    )


def test_trust_adjustment_cannot_push_score_below_zero(
    monkeypatch,
) -> None:

    monkeypatch.setattr(
        url_analyzer,
        "find_trust_match",
        lambda _: make_trust_match(
            adjustment=-20,
            level="corporate",
        ),
    )

    signal = (
        url_analyzer
        .calculate_trust_signal(
            score_before_trust=8,

            has_high_severity_evidence=False,

            normalized_url=object(),
        )
    )

    assert signal is not None

    assert (
        signal.applied_adjustment
        == -8
    )

    assert (
        8
        + signal.applied_adjustment
        == 0
    )


def test_strong_evidence_limits_trust_reduction_to_minus_5(
    monkeypatch,
) -> None:

    monkeypatch.setattr(
        url_analyzer,
        "find_trust_match",
        lambda _: make_trust_match(
            adjustment=-20,
            level="corporate",
        ),
    )

    signal = (
        url_analyzer
        .calculate_trust_signal(
            score_before_trust=80,

            has_high_severity_evidence=True,

            normalized_url=object(),
        )
    )

    assert signal is not None

    assert (
        signal.base_adjustment
        == -20
    )

    assert (
        signal.applied_adjustment
        == -5
    )


def test_no_whitelist_match_produces_no_trust_signal(
    monkeypatch,
) -> None:

    monkeypatch.setattr(
        url_analyzer,
        "find_trust_match",
        lambda _: None,
    )

    signal = (
        url_analyzer
        .calculate_trust_signal(
            score_before_trust=50,

            has_high_severity_evidence=False,

            normalized_url=object(),
        )
    )

    assert signal is None


# ============================================================
# PDF STRUCTURAL RULES
#
# Method:
# Equivalence Partitioning
# ============================================================


@pytest.mark.parametrize(
    (
        "field",
        "expected_code",
        "expected_score",
        "expected_severity",
    ),
    [
        (
            "has_javascript",
            "PDF_JAVASCRIPT",
            60,
            "high",
        ),
        (
            "has_launch_action",
            "PDF_LAUNCH_ACTION",
            70,
            "high",
        ),
        (
            "has_additional_actions",
            "PDF_ADDITIONAL_ACTIONS",
            10,
            "low",
        ),
    ],
)
def test_pdf_structural_signal_exact_score(
    field: str,
    expected_code: str,
    expected_score: int,
    expected_severity: str,
) -> None:

    parsed = make_parsed_pdf(
        **{
            field:
                True,
        }
    )

    evidence = (
        evaluate_pdf_structure(
            parsed
        )
    )

    assert len(
        evidence
    ) == 1

    item = evidence[0]

    assert (
        item.code
        == expected_code
    )

    assert (
        item.score
        == expected_score
    )

    assert (
        item.severity
        == expected_severity
    )


def test_pdf_embedded_file_is_medium_25() -> None:

    evidence = (
        evaluate_pdf_structure(
            make_parsed_pdf(
                embedded_file_count=1,
            )
        )
    )

    assert len(
        evidence
    ) == 1

    assert (
        evidence[0].code
        == "PDF_EMBEDDED_FILE"
    )

    assert (
        evidence[0].score
        == 25
    )

    assert (
        evidence[0].severity
        == "medium"
    )


def test_pdf_multiple_independent_signals_are_all_preserved() -> None:

    evidence = (
        evaluate_pdf_structure(
            make_parsed_pdf(
                has_javascript=True,

                has_launch_action=True,

                has_additional_actions=True,

                embedded_file_count=1,
            )
        )
    )

    by_code = {
        item.code:
            item.score
        for item
        in evidence
    }

    assert by_code == {
        "PDF_LAUNCH_ACTION":
            70,

        "PDF_JAVASCRIPT":
            60,

        "PDF_EMBEDDED_FILE":
            25,

        "PDF_ADDITIONAL_ACTIONS":
            10,
    }

    assert (
        sum(
            by_code.values()
        )
        == 165
    )


# ============================================================
# OOXML STRUCTURAL RULES
#
# Method:
# Equivalence Partitioning
# ============================================================


@pytest.mark.parametrize(
    (
        "parsed_changes",
        "expected_code",
        "expected_score",
    ),
    [
        (
            {
                "embedded_object_count":
                    1,
            },

            "OOXML_EMBEDDED_OBJECT",

            35,
        ),
        (
            {
                "external_non_http_relationship_count":
                    1,
            },

            (
                "OOXML_EXTERNAL_"
                "NON_HTTP_RELATIONSHIP"
            ),

            30,
        ),
        (
            {
                "document_type":
                    "xlsx",

                "external_link_count":
                    1,
            },

            "XLSX_EXTERNAL_LINKS",

            25,
        ),
        (
            {
                "document_type":
                    "xlsx",

                "hidden_sheet_count":
                    1,
            },

            "XLSX_HIDDEN_SHEETS",

            5,
        ),
    ],
)
def test_ooxml_structural_signal_exact_score(
    parsed_changes: dict,
    expected_code: str,
    expected_score: int,
) -> None:

    inspection = SimpleNamespace(
        evidence=[],
    )

    parsed = make_parsed_ooxml(
        **parsed_changes
    )

    evidence = (
        _build_structure_evidence(
            inspection=inspection,

            parsed=parsed,
        )
    )

    matching = [
        item
        for item
        in evidence
        if (
            item.code
            == expected_code
        )
    ]

    assert len(
        matching
    ) == 1

    assert (
        matching[0].score
        == expected_score
    )


def test_hidden_sheet_rule_is_specific_to_xlsx() -> None:

    inspection = SimpleNamespace(
        evidence=[],
    )

    parsed = make_parsed_ooxml(
        document_type="docx",

        hidden_sheet_count=1,
    )

    evidence = (
        _build_structure_evidence(
            inspection=inspection,

            parsed=parsed,
        )
    )

    codes = {
        item.code
        for item
        in evidence
    }

    assert (
        "XLSX_HIDDEN_SHEETS"
        not in codes
    )


# ============================================================
# FILE INSPECTOR
#
# Method:
# Equivalence Partitioning +
# Invariant Testing
# ============================================================


def test_extension_mismatch_has_exact_score_40() -> None:

    result = inspect_file(
        raw_file=build_docx(),

        filename="document.pdf",
    )

    assert (
        result.static_score
        == 40
    )

    assert (
        result.risk_level
        == "medium"
    )


def test_ooxml_macro_has_exact_score_60() -> None:

    result = inspect_file(
        raw_file=build_docx(
            include_macro=True,
        ),

        filename="document.docx",
    )

    assert (
        result.static_score
        == 60
    )

    assert (
        result.risk_level
        == "high"
    )


def test_macro_and_extension_mismatch_are_capped_at_100() -> None:

    result = inspect_file(
        raw_file=build_docx(
            include_macro=True,
        ),

        filename="document.pdf",
    )

    assert (
        result.static_score
        == 100
    )

    assert (
        result.risk_level
        == "high"
    )


# ============================================================
# MONOTONICITY
#
# Method:
# Property / Invariant Testing
# ============================================================


def test_url_ml_risk_is_monotonic() -> None:

    values = [
        calculate_ml_risk_score(
            ml_probability=(
                value / 1000
            ),

            ml_threshold=(
                MODEL_THRESHOLD
            ),
        )
        for value
        in range(
            0,
            1001,
        )
    ]

    assert (
        values
        == sorted(
            values
        )
    )


def test_url_heuristic_only_risk_is_monotonic() -> None:

    values = [
        calculate_combined_url_risk(
            heuristic_score=value,

            ml_probability=None,

            ml_threshold=None,

            threat_intelligence_score=None,
        )
        for value
        in range(
            0,
            101,
        )
    ]

    assert (
        values
        == sorted(
            values
        )
    )


def test_text_risk_is_monotonic_for_single_component() -> None:

    values = [
        calculate_combined_text_risk(
            text_score=value,

            nlp_score=0,

            url_score=0,
        )
        for value
        in range(
            0,
            101,
        )
    ]

    assert (
        values
        == sorted(
            values
        )
    )


def test_email_risk_is_monotonic_for_single_component() -> None:

    values = [
        calculate_email_risk(
            header_score=value,

            text_score=0,

            url_score=0,

            attachment_score=0,
        )
        for value
        in range(
            0,
            101,
        )
    ]

    assert (
        values
        == sorted(
            values
        )
    )


def test_file_risk_is_monotonic_for_single_component() -> None:

    values = [
        calculate_file_risk(
            structural_score=value,

            text_score=0,

            url_score=0,
        )
        for value
        in range(
            0,
            101,
        )
    ]

    assert (
        values
        == sorted(
            values
        )
    )


# ============================================================
# RANGE INVARIANT
# ============================================================


@pytest.mark.parametrize(
    (
        "structural_score",
        "text_score",
        "url_score",
    ),
    [
        (
            0,
            0,
            0,
        ),
        (
            24,
            24,
            24,
        ),
        (
            25,
            25,
            25,
        ),
        (
            59,
            59,
            59,
        ),
        (
            60,
            60,
            60,
        ),
        (
            100,
            100,
            100,
        ),
    ],
)
def test_file_risk_always_stays_inside_scale(
    structural_score: int,
    text_score: int,
    url_score: int,
) -> None:

    result = (
        calculate_file_risk(
            structural_score=(
                structural_score
            ),

            text_score=(
                text_score
            ),

            url_score=(
                url_score
            ),
        )
    )

    assert (
        0
        <= result
        <= 100
    )