from __future__ import annotations

import hashlib
import io
import re
import unicodedata
import zipfile

from pathlib import (
    Path,
    PurePosixPath,
)

from app.analyzers.file.schemas import (
    DetectedFileType,
    FileEvidence,
    FileInspectionResult,
)


MAX_FILE_SIZE_BYTES = (
    25
    * 1024
    * 1024
)

MAX_ZIP_ENTRIES = 5000

MAX_ZIP_UNCOMPRESSED_BYTES = (
    150
    * 1024
    * 1024
)

MAX_ZIP_COMPRESSION_RATIO = 200.0


EXPECTED_EXTENSIONS = {
    "pdf": "pdf",
    "docx": "docx",
    "xlsx": "xlsx",
}


class FileInspectionError(
    ValueError
):
    """
    Ошибка безопасной проверки файла.
    """


def normalize_filename(
    filename: str | None,
) -> tuple[
    str,
    str | None,
]:
    """
    Удаляет пользовательский путь
    и управляющие символы.
    """

    if not filename:
        return (
            "document",
            None,
        )

    prepared = unicodedata.normalize(
        "NFKC",
        str(filename),
    )

    prepared = (
        prepared
        .replace("\\", "/")
        .rsplit(
            "/",
            maxsplit=1,
        )[-1]
    )

    prepared = re.sub(
        r"[\x00-\x1f\x7f]",
        "",
        prepared,
    ).strip()

    if not prepared:
        prepared = "document"

    suffix = (
        Path(prepared)
        .suffix
        .lower()
    )

    extension = (
        suffix[1:]
        if suffix
        else None
    )

    return (
        prepared,
        extension,
    )


def determine_risk_level(
    score: int,
) -> str:
    if score >= 60:
        return "high"

    if score >= 25:
        return "medium"

    return "low"


def validate_zip_entry_name(
    name: str,
) -> None:
    """
    Не допускает path traversal
    внутри ZIP-пакета.
    """

    normalized = (
        name
        .replace("\\", "/")
    )

    path = PurePosixPath(
        normalized
    )

    if path.is_absolute():
        raise FileInspectionError(
            "ZIP-пакет содержит "
            "абсолютный путь."
        )

    if ".." in path.parts:
        raise FileInspectionError(
            "ZIP-пакет содержит "
            "небезопасный относительный путь."
        )


def inspect_zip_package(
    raw_file: bytes,
) -> tuple[
    DetectedFileType,
    int,
    int,
    bool,
]:
    """
    Проверяет OOXML ZIP-контейнер
    без извлечения на диск.
    """

    try:
        archive = zipfile.ZipFile(
            io.BytesIO(
                raw_file
            ),
            mode="r",
        )

    except zipfile.BadZipFile as error:
        raise FileInspectionError(
            "Повреждённый ZIP-контейнер."
        ) from error

    with archive:
        entries = archive.infolist()

        if (
            len(entries)
            > MAX_ZIP_ENTRIES
        ):
            raise FileInspectionError(
                "В документе слишком много "
                "элементов ZIP-контейнера."
            )

        total_uncompressed = 0
        total_compressed = 0

        entry_names: set[str] = set()

        has_macros = False

        for entry in entries:
            validate_zip_entry_name(
                entry.filename
            )

            total_uncompressed += (
                entry.file_size
            )

            total_compressed += (
                entry.compress_size
            )

            if (
                total_uncompressed
                > MAX_ZIP_UNCOMPRESSED_BYTES
            ):
                raise FileInspectionError(
                    "Распакованный размер "
                    "документа превышает "
                    "безопасный лимит."
                )

            normalized_name = (
                entry.filename
                .replace("\\", "/")
            )

            entry_names.add(
                normalized_name
            )

            if normalized_name.lower().endswith(
                "vbaproject.bin"
            ):
                has_macros = True

        if total_uncompressed > 0:
            if total_compressed <= 0:
                raise FileInspectionError(
                    "Обнаружен аномальный "
                    "ZIP-контейнер."
                )

            compression_ratio = (
                total_uncompressed
                / total_compressed
            )

            if (
                compression_ratio
                > MAX_ZIP_COMPRESSION_RATIO
            ):
                raise FileInspectionError(
                    "Обнаружен подозрительно "
                    "высокий коэффициент "
                    "ZIP-сжатия."
                )

        if (
            "word/document.xml"
            in entry_names
        ):
            detected_type: DetectedFileType = (
                "docx"
            )

        elif (
            "xl/workbook.xml"
            in entry_names
        ):
            detected_type = "xlsx"

        else:
            raise FileInspectionError(
                "ZIP-файл не является "
                "поддерживаемым DOCX или XLSX."
            )

        return (
            detected_type,
            len(entries),
            total_uncompressed,
            has_macros,
        )


def detect_file_type(
    raw_file: bytes,
) -> tuple[
    DetectedFileType,
    bool,
    int | None,
    int | None,
    bool,
]:
    """
    Определяет настоящий тип
    по содержимому файла.
    """

    # PDF header допускается искать
    # в начале файла, а не только
    # строго с нулевой позиции.
    if (
        b"%PDF-"
        in raw_file[:1024]
    ):
        return (
            "pdf",
            False,
            None,
            None,
            False,
        )

    stream = io.BytesIO(
        raw_file
    )

    if zipfile.is_zipfile(
        stream
    ):
        (
            detected_type,
            entry_count,
            uncompressed_size,
            has_macros,
        ) = inspect_zip_package(
            raw_file
        )

        return (
            detected_type,
            True,
            entry_count,
            uncompressed_size,
            has_macros,
        )

    raise FileInspectionError(
        "Формат файла не распознан. "
        "Поддерживаются PDF, DOCX и XLSX."
    )


def inspect_file(
    *,
    raw_file: bytes,
    filename: str | None,
) -> FileInspectionResult:
    """
    Выполняет безопасную первичную
    проверку документа.
    """

    if not isinstance(
        raw_file,
        bytes,
    ):
        raise FileInspectionError(
            "Файл должен быть передан "
            "в бинарном виде."
        )

    if not raw_file:
        raise FileInspectionError(
            "Файл пуст."
        )

    if (
        len(raw_file)
        > MAX_FILE_SIZE_BYTES
    ):
        max_megabytes = (
            MAX_FILE_SIZE_BYTES
            // 1024
            // 1024
        )

        raise FileInspectionError(
            "Файл слишком большой. "
            f"Максимальный размер: "
            f"{max_megabytes} МБ."
        )

    (
        safe_filename,
        extension,
    ) = normalize_filename(
        filename
    )

    (
        detected_type,
        is_zip_based,
        zip_entry_count,
        zip_uncompressed_size,
        has_macros,
    ) = detect_file_type(
        raw_file
    )

    expected_extension = (
        EXPECTED_EXTENSIONS[
            detected_type
        ]
    )

    extension_matches_content = (
        extension
        == expected_extension
    )

    evidence: list[
        FileEvidence
    ] = []

    if not extension_matches_content:
        evidence.append(
            FileEvidence(
                code=(
                    "FILE_EXTENSION_MISMATCH"
                ),
                category="format",
                title=(
                    "Расширение не соответствует "
                    "содержимому файла"
                ),
                description=(
                    f"Файл имеет расширение "
                    f"«{extension or 'отсутствует'}», "
                    f"но его содержимое определено "
                    f"как {detected_type.upper()}."
                ),
                score=40,
                severity="medium",
            )
        )

    if has_macros:
        evidence.append(
            FileEvidence(
                code=(
                    "FILE_OOXML_MACRO_PAYLOAD"
                ),
                category="macro",
                title=(
                    "В OOXML-пакете обнаружен "
                    "VBA-компонент"
                ),
                description=(
                    "В структуре документа найден "
                    "vbaProject.bin. Код макроса "
                    "не выполнялся."
                ),
                score=60,
                severity="high",
            )
        )

    static_score = min(
        sum(
            item.score
            for item in evidence
        ),
        100,
    )

    sha256 = hashlib.sha256(
        raw_file
    ).hexdigest()

    return FileInspectionResult(
        safe_filename=(
            safe_filename
        ),

        extension=(
            extension
        ),

        detected_type=(
            detected_type
        ),

        size_bytes=len(
            raw_file
        ),

        sha256=sha256,

        extension_matches_content=(
            extension_matches_content
        ),

        is_zip_based=(
            is_zip_based
        ),

        zip_entry_count=(
            zip_entry_count
        ),

        zip_uncompressed_size=(
            zip_uncompressed_size
        ),

        has_macros=(
            has_macros
        ),

        static_score=(
            static_score
        ),

        risk_level=(
            determine_risk_level(
                static_score
            )
        ),

        evidence=evidence,

        inspector_version=(
            "file-inspector-1.0"
        ),
    )