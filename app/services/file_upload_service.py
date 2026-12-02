from __future__ import annotations

from pathlib import Path

from fastapi import UploadFile

from app.analyzers.file.inspector import (
    MAX_FILE_SIZE_BYTES,
)


class FileUploadError(
    ValueError
):
    """
    Ошибка пользовательской
    загрузки документа.
    """


SUPPORTED_EXTENSIONS = {
    ".pdf",
    ".docx",
    ".xlsx",
}


def normalize_uploaded_filename(
    filename: str | None,
) -> str:

    if not filename:
        return "document"

    prepared = (
        str(
            filename
        )
        .replace(
            "\\",
            "/",
        )
        .rsplit(
            "/",
            maxsplit=1,
        )[-1]
        .strip()
    )

    return (
        prepared
        or "document"
    )


def validate_supported_filename(
    filename: str,
) -> None:

    extension = (
        Path(
            filename
        )
        .suffix
        .lower()
    )

    if (
        extension
        not in SUPPORTED_EXTENSIONS
    ):
        raise FileUploadError(
            "Поддерживаются документы "
            "PDF, DOCX и XLSX."
        )


def validate_pdf_filename(
    filename: str,
) -> None:
    """
    Оставлено для PDF-only API
    и существующего Deep fallback.
    """

    extension = (
        Path(
            filename
        )
        .suffix
        .lower()
    )

    if extension != ".pdf":
        raise FileUploadError(
            "Выберите файл "
            "с расширением .pdf."
        )


async def _read_upload_bytes(
    uploaded_file: UploadFile,
) -> bytes:

    try:

        raw_file = await uploaded_file.read(
            MAX_FILE_SIZE_BYTES
            + 1
        )

    finally:

        await uploaded_file.close()

    if not raw_file:
        raise FileUploadError(
            "Загруженный файл пуст."
        )

    if (
        len(
            raw_file
        )
        > MAX_FILE_SIZE_BYTES
    ):

        max_megabytes = (
            MAX_FILE_SIZE_BYTES
            // 1024
            // 1024
        )

        raise FileUploadError(
            "Файл слишком большой. "
            f"Максимальный размер: "
            f"{max_megabytes} МБ."
        )

    return raw_file


async def read_supported_document_upload(
    uploaded_file: UploadFile,
) -> tuple[
    str,
    bytes,
]:

    filename = (
        normalize_uploaded_filename(
            uploaded_file.filename
        )
    )

    validate_supported_filename(
        filename
    )

    raw_file = (
        await _read_upload_bytes(
            uploaded_file
        )
    )

    return (
        filename,
        raw_file,
    )


async def read_pdf_upload(
    uploaded_file: UploadFile,
) -> tuple[
    str,
    bytes,
]:
    """
    Backward-compatible PDF-only reader.
    """

    filename = (
        normalize_uploaded_filename(
            uploaded_file.filename
        )
    )

    validate_pdf_filename(
        filename
    )

    raw_file = (
        await _read_upload_bytes(
            uploaded_file
        )
    )

    return (
        filename,
        raw_file,
    )
