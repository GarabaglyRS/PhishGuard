from __future__ import annotations

import io
import zipfile

import pytest

from app.analyzers.file.inspector import (
    FileInspectionError,
    inspect_file,
)


def build_zip(
    files: dict[
        str,
        bytes,
    ],
) -> bytes:
    buffer = io.BytesIO()

    with zipfile.ZipFile(
        buffer,
        mode="w",
        compression=zipfile.ZIP_DEFLATED,
    ) as archive:

        for (
            filename,
            content,
        ) in files.items():

            archive.writestr(
                filename,
                content,
            )

    return buffer.getvalue()


def make_docx(
    *,
    include_macro: bool = False,
) -> bytes:
    files = {
        "[Content_Types].xml": (
            b"<Types></Types>"
        ),

        "_rels/.rels": (
            b"<Relationships></Relationships>"
        ),

        "word/document.xml": (
            b"<document></document>"
        ),
    }

    if include_macro:
        files[
            "word/vbaProject.bin"
        ] = b"fake macro"

    return build_zip(
        files
    )


def make_xlsx() -> bytes:
    return build_zip(
        {
            "[Content_Types].xml": (
                b"<Types></Types>"
            ),

            "_rels/.rels": (
                b"<Relationships></Relationships>"
            ),

            "xl/workbook.xml": (
                b"<workbook></workbook>"
            ),
        }
    )


def test_pdf_is_detected() -> None:
    raw_file = (
        b"%PDF-1.7\n"
        b"1 0 obj\n"
        b"<<>>\n"
        b"endobj\n"
        b"%%EOF"
    )

    result = inspect_file(
        raw_file=raw_file,
        filename="report.pdf",
    )

    assert (
        result.detected_type
        == "pdf"
    )

    assert (
        result.extension_matches_content
        is True
    )

    assert (
        result.static_score
        == 0
    )

    assert len(
        result.sha256
    ) == 64


def test_docx_is_detected() -> None:
    result = inspect_file(
        raw_file=make_docx(),
        filename="report.docx",
    )

    assert (
        result.detected_type
        == "docx"
    )

    assert (
        result.is_zip_based
        is True
    )

    assert (
        result.extension_matches_content
        is True
    )


def test_xlsx_is_detected() -> None:
    result = inspect_file(
        raw_file=make_xlsx(),
        filename="table.xlsx",
    )

    assert (
        result.detected_type
        == "xlsx"
    )

    assert (
        result.extension_matches_content
        is True
    )


def test_extension_mismatch_is_detected() -> None:
    result = inspect_file(
        raw_file=make_docx(),
        filename="document.pdf",
    )

    assert (
        result.detected_type
        == "docx"
    )

    assert (
        result.extension_matches_content
        is False
    )

    codes = {
        item.code
        for item
        in result.evidence
    }

    assert (
        "FILE_EXTENSION_MISMATCH"
        in codes
    )

    assert (
        result.static_score
        >= 25
    )


def test_macro_payload_is_detected() -> None:
    result = inspect_file(
        raw_file=make_docx(
            include_macro=True
        ),
        filename="document.docx",
    )

    codes = {
        item.code
        for item
        in result.evidence
    }

    assert (
        "FILE_OOXML_MACRO_PAYLOAD"
        in codes
    )

    assert (
        result.has_macros
        is True
    )

    assert (
        result.risk_level
        == "high"
    )


def test_zip_path_traversal_is_rejected() -> None:
    raw_file = build_zip(
        {
            "word/document.xml": (
                b"<document></document>"
            ),

            "../payload.exe": (
                b"payload"
            ),
        }
    )

    with pytest.raises(
        FileInspectionError
    ):
        inspect_file(
            raw_file=raw_file,
            filename="document.docx",
        )


def test_unknown_format_is_rejected() -> None:
    with pytest.raises(
        FileInspectionError
    ):
        inspect_file(
            raw_file=(
                b"this is not "
                b"a supported document"
            ),
            filename="document.bin",
        )


def test_user_path_is_removed_from_filename() -> None:
    raw_file = (
        b"%PDF-1.7\n"
        b"%%EOF"
    )

    result = inspect_file(
        raw_file=raw_file,
        filename=(
            "../../secret/report.pdf"
        ),
    )

    assert (
        result.safe_filename
        == "report.pdf"
    )