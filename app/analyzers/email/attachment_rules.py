from __future__ import annotations

from pathlib import Path

from app.analyzers.email.schemas import (
    EmailAttachmentInfo,
    EmailEvidence,
)


EXECUTABLE_EXTENSIONS = {
    "exe",
    "com",
    "scr",
    "msi",
    "dll",
    "cpl",
    "jar",
}


SCRIPT_EXTENSIONS = {
    "bat",
    "cmd",
    "ps1",
    "js",
    "jse",
    "vbs",
    "vbe",
    "wsf",
    "wsh",
    "hta",
}


SHORTCUT_EXTENSIONS = {
    "lnk",
    "url",
}


MACRO_OFFICE_EXTENSIONS = {
    "docm",
    "dotm",
    "xlsm",
    "xltm",
    "xlam",
    "pptm",
    "potm",
    "ppam",
    "ppsm",
    "xlsb",
}


ARCHIVE_OR_IMAGE_EXTENSIONS = {
    "zip",
    "rar",
    "7z",
    "iso",
    "img",
}


ACTIVE_DOCUMENT_EXTENSIONS = {
    "html",
    "htm",
    "svg",
}


DECOY_EXTENSIONS = {
    "pdf",
    "doc",
    "docx",
    "xls",
    "xlsx",
    "ppt",
    "pptx",
    "jpg",
    "jpeg",
    "png",
    "txt",
}


def get_filename_extensions(
    filename: str,
) -> list[str]:
    """
    Возвращает все расширения имени.

    invoice.pdf.exe
    ->
    ["pdf", "exe"]
    """

    suffixes = Path(
        filename.lower()
    ).suffixes

    return [
        suffix.lstrip(".")
        for suffix in suffixes
        if suffix
    ]


def evaluate_attachment(
    attachment: EmailAttachmentInfo,
) -> list[
    EmailEvidence
]:
    """
    Выполняет только статический
    анализ метаданных вложения.
    """

    evidence: list[
        EmailEvidence
    ] = []

    extension = (
        attachment.extension
        or ""
    ).lower()

    filename = (
        attachment.safe_filename
    )

    if extension in EXECUTABLE_EXTENSIONS:
        evidence.append(
            EmailEvidence(
                code=(
                    "EMAIL_ATTACHMENT_EXECUTABLE"
                ),
                category="attachment",
                title=(
                    "Исполняемый файл во вложении"
                ),
                description=(
                    f"Вложение «{filename}» имеет "
                    "исполняемый тип файла. "
                    "Содержимое файла не запускалось."
                ),
                score=60,
                severity="high",
            )
        )

    elif extension in SCRIPT_EXTENSIONS:
        evidence.append(
            EmailEvidence(
                code=(
                    "EMAIL_ATTACHMENT_SCRIPT"
                ),
                category="attachment",
                title=(
                    "Скриптовый файл во вложении"
                ),
                description=(
                    f"Вложение «{filename}» имеет "
                    "расширение исполняемого скрипта."
                ),
                score=60,
                severity="high",
            )
        )

    elif extension in SHORTCUT_EXTENSIONS:
        evidence.append(
            EmailEvidence(
                code=(
                    "EMAIL_ATTACHMENT_SHORTCUT"
                ),
                category="attachment",
                title=(
                    "Файл-ссылка во вложении"
                ),
                description=(
                    f"Вложение «{filename}» является "
                    "ярлыком или интернет-ссылкой."
                ),
                score=50,
                severity="high",
            )
        )

    elif extension in MACRO_OFFICE_EXTENSIONS:
        evidence.append(
            EmailEvidence(
                code=(
                    "EMAIL_ATTACHMENT_MACRO_OFFICE"
                ),
                category="attachment",
                title=(
                    "Office-документ с поддержкой макросов"
                ),
                description=(
                    f"Расширение файла «{filename}» "
                    "допускает активное содержимое "
                    "или макросы. На данном этапе "
                    "содержимое файла не выполняется."
                ),
                score=35,
                severity="high",
            )
        )

    elif extension in ACTIVE_DOCUMENT_EXTENSIONS:
        evidence.append(
            EmailEvidence(
                code=(
                    "EMAIL_ATTACHMENT_ACTIVE_DOCUMENT"
                ),
                category="attachment",
                title=(
                    "Активный документ во вложении"
                ),
                description=(
                    f"Файл «{filename}» способен "
                    "содержать активные элементы "
                    "или внешние ссылки."
                ),
                score=20,
                severity="medium",
            )
        )

    elif extension in ARCHIVE_OR_IMAGE_EXTENSIONS:
        evidence.append(
            EmailEvidence(
                code=(
                    "EMAIL_ATTACHMENT_CONTAINER"
                ),
                category="attachment",
                title=(
                    "Контейнер или архив во вложении"
                ),
                description=(
                    f"Файл «{filename}» может содержать "
                    "другие файлы. Само наличие архива "
                    "не означает фишинг."
                ),
                score=10,
                severity="low",
            )
        )

    extensions = (
        get_filename_extensions(
            filename
        )
    )

    if len(extensions) >= 2:
        previous_extension = (
            extensions[-2]
        )

        final_extension = (
            extensions[-1]
        )

        dangerous_final_extension = (
            final_extension
            in EXECUTABLE_EXTENSIONS
            or final_extension
            in SCRIPT_EXTENSIONS
            or final_extension
            in SHORTCUT_EXTENSIONS
        )

        if (
            previous_extension
            in DECOY_EXTENSIONS
            and dangerous_final_extension
        ):
            evidence.append(
                EmailEvidence(
                    code=(
                        "EMAIL_ATTACHMENT_DOUBLE_EXTENSION"
                    ),
                    category="attachment",
                    title=(
                        "Маскировка двойным расширением"
                    ),
                    description=(
                        f"Имя «{filename}» может "
                        "создавать впечатление документа, "
                        "хотя фактическое последнее "
                        "расширение является потенциально "
                        "опасным."
                    ),
                    score=25,
                    severity="high",
                )
            )

    return evidence


def evaluate_attachments(
    attachments: list[
        EmailAttachmentInfo
    ],
) -> list[
    EmailEvidence
]:
    """
    Анализирует все вложения.
    """

    evidence: list[
        EmailEvidence
    ] = []

    for attachment in attachments:
        evidence.extend(
            evaluate_attachment(
                attachment
            )
        )

    evidence.sort(
        key=lambda item: (
            item.score,
            item.code,
        ),
        reverse=True,
    )

    return evidence