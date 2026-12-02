from __future__ import annotations

from app.analyzers.email.eml_parser import (
    EmailAttachmentPayload,
)
from app.analyzers.file.inspector import (
    FileInspectionError,
    detect_file_type,
)
from app.analyzers.file.pdf_analyzer import (
    analyze_pdf,
)
from app.analyzers.file.pdf_parser import (
    PdfParsingError,
)
from app.analyzers.file.pdf_schemas import (
    PdfAnalysisResult,
)


def analyze_pdf_email_attachments(
    attachments: list[
        EmailAttachmentPayload
    ],
) -> list[
    PdfAnalysisResult
]:
    """
    Ищет среди вложений реальные PDF
    и передаёт их PDF Analyzer.

    Решение принимается по содержимому,
    а не только по имени или MIME.

    DOCX/XLSX будут подключены
    отдельными анализаторами позже.
    """

    results: list[
        PdfAnalysisResult
    ] = []

    for attachment in attachments:

        if not attachment.payload:
            continue

        try:
            (
                detected_type,
                _is_zip_based,
                _zip_entry_count,
                _zip_uncompressed_size,
                _has_macros,
            ) = detect_file_type(
                attachment.payload
            )

        except FileInspectionError:
            continue

        if detected_type != "pdf":
            continue

        try:
            pdf_result = analyze_pdf(
                raw_pdf=(
                    attachment.payload
                ),

                filename=(
                    attachment
                    .info
                    .safe_filename
                ),
            )

        except (
            FileInspectionError,
            PdfParsingError,
            ValueError,
        ):
            # Ошибка отдельного вложения
            # не должна ломать анализ
            # всего электронного письма.
            continue

        results.append(
            pdf_result
        )

    return results