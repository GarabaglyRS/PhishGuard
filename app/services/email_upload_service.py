from __future__ import annotations

from pathlib import Path

from fastapi import UploadFile

from app.analyzers.email.eml_parser import (
    MAX_EML_SIZE_BYTES,
)


class EmailUploadError(
    ValueError
):
    """
    Ошибка пользовательской
    загрузки EML-файла.
    """


def normalize_uploaded_filename(
    filename: str | None,
) -> str:
    """
    Возвращает только имя файла,
    без пользовательского пути.
    """

    if not filename:
        return "message.eml"

    prepared = (
        str(filename)
        .replace("\\", "/")
        .rsplit("/", maxsplit=1)[-1]
        .strip()
    )

    return (
        prepared
        or "message.eml"
    )


def validate_eml_filename(
    filename: str,
) -> None:
    """
    На пользовательском интерфейсе
    принимаем файлы с расширением .eml.

    Само расширение не доказывает,
    что содержимое корректно:
    структуру затем проверит EML-парсер.
    """

    extension = (
        Path(filename)
        .suffix
        .lower()
    )

    if extension != ".eml":
        raise EmailUploadError(
            "Выберите файл с расширением .eml."
        )


async def read_eml_upload(
    uploaded_file: UploadFile,
) -> tuple[
    str,
    bytes,
]:
    """
    Безопасно читает загруженный EML.

    Файл не сохраняется в пользовательскую
    директорию приложения.

    Читаем максимум разрешённый размер + 1 байт,
    чтобы корректно определить превышение лимита.
    """

    filename = (
        normalize_uploaded_filename(
            uploaded_file.filename
        )
    )

    validate_eml_filename(
        filename
    )

    try:
        raw_eml = await uploaded_file.read(
            MAX_EML_SIZE_BYTES + 1
        )

    finally:
        await uploaded_file.close()

    if not raw_eml:
        raise EmailUploadError(
            "Загруженный EML-файл пуст."
        )

    if (
        len(raw_eml)
        > MAX_EML_SIZE_BYTES
    ):
        max_megabytes = (
            MAX_EML_SIZE_BYTES
            // 1024
            // 1024
        )

        raise EmailUploadError(
            "EML-файл слишком большой. "
            f"Максимальный размер: "
            f"{max_megabytes} МБ."
        )

    return (
        filename,
        raw_eml,
    )