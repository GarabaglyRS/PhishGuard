from __future__ import annotations

from sqlalchemy.orm import Session

from app.analyzers.file.inspector import (
    inspect_file,
)
from app.analyzers.file.ooxml_analyzer import (
    analyze_ooxml,
)
from app.analyzers.file.ooxml_schemas import (
    OoxmlAnalysisResult,
)
from app.analyzers.file.pdf_analyzer import (
    analyze_pdf,
)
from app.analyzers.file.pdf_schemas import (
    PdfAnalysisResult,
)
from app.services.file_analysis_history_service import (
    save_ooxml_analysis,
    save_pdf_analysis,
)


FileAnalysisResult = (
    PdfAnalysisResult
    | OoxmlAnalysisResult
)


def analyze_and_store_file(
    *,
    raw_file: bytes,
    filename: str | None,
    database: Session,
) -> FileAnalysisResult:

    inspection = inspect_file(
        raw_file=raw_file,
        filename=filename,
    )

    if (
        inspection.detected_type
        == "pdf"
    ):

        result = analyze_pdf(
            raw_pdf=raw_file,
            filename=filename,
        )

        record = save_pdf_analysis(
            result=result,
            database=database,
        )

    else:

        result = analyze_ooxml(
            raw_file=raw_file,
            filename=filename,
        )

        record = save_ooxml_analysis(
            result=result,
            database=database,
        )

    return result.model_copy(
        update={
            "analysis_id": (
                record.id
            )
        }
    )


def analyze_and_store_pdf(
    *,
    raw_pdf: bytes,
    filename: str | None,
    database: Session,
) -> PdfAnalysisResult:
    """
    Сохраняем прежний публичный helper.
    """

    result = analyze_and_store_file(
        raw_file=raw_pdf,
        filename=filename,
        database=database,
    )

    if not isinstance(
        result,
        PdfAnalysisResult,
    ):
        raise ValueError(
            "Переданный файл не является PDF."
        )

    return result
