from app.analyzers.file.pdf_rules import (
    evaluate_pdf_structure,
)
from app.analyzers.file.pdf_schemas import (
    ParsedPdfContent,
)


def make_parsed_pdf(
    *,
    has_javascript: bool = False,
    has_launch_action: bool = False,
    embedded_file_count: int = 0,
):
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

        has_additional_actions=False,

        has_launch_action=(
            has_launch_action
        ),

        embedded_file_count=(
            embedded_file_count
        ),

        annotation_urls=[],
    )


def get_codes(
    evidence,
) -> set[str]:
    return {
        item.code
        for item
        in evidence
    }


def test_javascript_is_high_risk_evidence() -> None:
    evidence = evaluate_pdf_structure(
        make_parsed_pdf(
            has_javascript=True
        )
    )

    assert (
        "PDF_JAVASCRIPT"
        in get_codes(
            evidence
        )
    )


def test_launch_action_is_detected() -> None:
    evidence = evaluate_pdf_structure(
        make_parsed_pdf(
            has_launch_action=True
        )
    )

    assert (
        "PDF_LAUNCH_ACTION"
        in get_codes(
            evidence
        )
    )


def test_embedded_file_is_detected() -> None:
    evidence = evaluate_pdf_structure(
        make_parsed_pdf(
            embedded_file_count=1
        )
    )

    assert (
        "PDF_EMBEDDED_FILE"
        in get_codes(
            evidence
        )
    )