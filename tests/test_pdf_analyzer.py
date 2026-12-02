from __future__ import annotations

import io

from pypdf import PdfWriter

from app.analyzers.file.pdf_analyzer import (
    analyze_pdf,
)


def build_pdf(
    writer: PdfWriter,
) -> bytes:
    buffer = io.BytesIO()

    writer.write(
        buffer
    )

    return buffer.getvalue()


def test_safe_blank_pdf_does_not_crash() -> None:
    writer = PdfWriter()

    writer.add_blank_page(
        width=595,
        height=842,
    )

    result = analyze_pdf(
        raw_pdf=build_pdf(
            writer
        ),
        filename="document.pdf",
    )

    assert (
        result.inspection.detected_type
        == "pdf"
    )

    assert (
        result.page_count
        == 1
    )

    assert (
        result.score
        < 25
    )

    # Пустой PDF нельзя считать
    # полностью проанализированным.
    assert (
        result.analysis_limited
        is True
    )


def test_javascript_pdf_is_high_risk() -> None:
    writer = PdfWriter()

    writer.add_blank_page(
        width=595,
        height=842,
    )

    writer.add_js(
        "app.alert('test');"
    )

    result = analyze_pdf(
        raw_pdf=build_pdf(
            writer
        ),
        filename="document.pdf",
    )

    assert (
        result.has_javascript
        is True
    )

    assert (
        result.structural_score
        >= 60
    )

    assert (
        result.risk_level
        == "high"
    )


def test_embedded_file_pdf_is_suspicious() -> None:
    writer = PdfWriter()

    writer.add_blank_page(
        width=595,
        height=842,
    )

    writer.add_attachment(
        "payload.bin",
        b"payload",
    )

    result = analyze_pdf(
        raw_pdf=build_pdf(
            writer
        ),
        filename="document.pdf",
    )

    assert (
        result.embedded_file_count
        >= 1
    )

    assert (
        result.structural_score
        >= 25
    )