from __future__ import annotations

from app.analyzers.file.pdf_schemas import (
    ParsedPdfContent,
)
from app.analyzers.file.schemas import (
    FileEvidence,
)


def evaluate_pdf_structure(
    parsed: ParsedPdfContent,
) -> list[
    FileEvidence
]:
    evidence: list[
        FileEvidence
    ] = []

    if parsed.has_javascript:
        evidence.append(
            FileEvidence(
                code="PDF_JAVASCRIPT",
                category="pdf_structure",
                title=(
                    "В PDF обнаружен JavaScript"
                ),
                description=(
                    "Документ содержит JavaScript-"
                    "структуры. Код не выполнялся."
                ),
                score=60,
                severity="high",
            )
        )

    if parsed.has_launch_action:
        evidence.append(
            FileEvidence(
                code="PDF_LAUNCH_ACTION",
                category="pdf_structure",
                title=(
                    "В PDF обнаружено Launch-действие"
                ),
                description=(
                    "PDF содержит действие типа Launch, "
                    "которое может запрашивать запуск "
                    "внешнего объекта или приложения. "
                    "Действие не выполнялось."
                ),
                score=70,
                severity="high",
            )
        )

    if parsed.has_additional_actions:
        evidence.append(
            FileEvidence(
                code="PDF_ADDITIONAL_ACTIONS",
                category="pdf_structure",
                title=(
                    "В PDF обнаружены "
                    "дополнительные действия"
                ),
                description=(
                    "В структуре документа присутствует "
                    "Additional Actions. Само наличие "
                    "таких действий не доказывает "
                    "вредоносность."
                ),
                score=10,
                severity="low",
            )
        )

    if (
        parsed.embedded_file_count
        > 0
    ):
        evidence.append(
            FileEvidence(
                code="PDF_EMBEDDED_FILE",
                category="pdf_structure",
                title=(
                    "В PDF обнаружены "
                    "встроенные файлы"
                ),
                description=(
                    "PDF содержит встроенные файлы. "
                    "Они не открывались и "
                    "не выполнялись."
                ),
                score=25,
                severity="medium",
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