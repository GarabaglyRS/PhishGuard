from __future__ import annotations

import io

from pypdf import PdfWriter

from app.analyzers.file.pdf_parser import (
    parse_pdf_content,
)


def build_pdf(
    writer: PdfWriter,
) -> bytes:
    buffer = io.BytesIO()

    writer.write(
        buffer
    )

    return buffer.getvalue()


def test_blank_pdf_is_parsed() -> None:
    writer = PdfWriter()

    writer.add_blank_page(
        width=595,
        height=842,
    )

    result = parse_pdf_content(
        build_pdf(
            writer
        )
    )

    assert result.page_count == 1

    assert (
        result.has_javascript
        is False
    )

    assert (
        result.has_launch_action
        is False
    )


def test_pdf_javascript_is_detected() -> None:
    writer = PdfWriter()

    writer.add_blank_page(
        width=595,
        height=842,
    )

    writer.add_js(
        "app.alert('test');"
    )

    result = parse_pdf_content(
        build_pdf(
            writer
        )
    )

    assert (
        result.has_javascript
        is True
    )


def test_pdf_attachment_is_detected() -> None:
    writer = PdfWriter()

    writer.add_blank_page(
        width=595,
        height=842,
    )

    writer.add_attachment(
        "note.txt",
        b"test attachment",
    )

    result = parse_pdf_content(
        build_pdf(
            writer
        )
    )

    assert (
        result.embedded_file_count
        >= 1
    )


def test_pdf_uri_annotation_is_extracted() -> None:
    writer = PdfWriter()

    writer.add_blank_page(
        width=595,
        height=842,
    )

    writer.add_uri(
        page_number=0,
        uri=(
            "https://example.com/"
            "login?token=test"
        ),
        rect=[
            0,
            0,
            100,
            20,
        ],
    )

    result = parse_pdf_content(
        build_pdf(
            writer
        )
    )

    assert (
        "https://example.com/"
        "login?token=test"
        in result.annotation_urls
    )