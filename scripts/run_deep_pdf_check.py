from __future__ import annotations

import argparse
import sys
import time

from pathlib import Path

from app.analyzers.file.deep_document_nlp_service import (
    analyze_document_with_deep_nlp,
)
from app.analyzers.file.inspector import (
    FileInspectionError,
    inspect_file,
)
from app.analyzers.file.pdf_parser import (
    PdfParsingError,
    parse_pdf_content,
)


def print_separator() -> None:

    print()

    print(
        "=" * 70
    )

    print()


def analyze_pdf_path(
    pdf_path: Path,
) -> None:

    print_separator()

    print(
        f"PDF: {pdf_path.name}"
    )

    if not pdf_path.exists():

        print(
            "ERROR: файл не найден."
        )

        return

    if not pdf_path.is_file():

        print(
            "ERROR: путь не является файлом."
        )

        return

    total_started = (
        time.perf_counter()
    )

    read_started = (
        time.perf_counter()
    )

    try:
        raw_pdf = (
            pdf_path.read_bytes()
        )

    except OSError as error:

        print(
            "ERROR: не удалось прочитать файл:"
        )

        print(
            f"{type(error).__name__}: {error}"
        )

        return

    read_seconds = (
        time.perf_counter()
        - read_started
    )

    inspector_started = (
        time.perf_counter()
    )

    try:
        inspection = inspect_file(
            raw_file=raw_pdf,
            filename=pdf_path.name,
        )

    except FileInspectionError as error:

        print(
            "ERROR: File Inspector отклонил файл:"
        )

        print(
            str(error)
        )

        return

    inspector_seconds = (
        time.perf_counter()
        - inspector_started
    )

    if (
        inspection.detected_type
        != "pdf"
    ):
        print(
            "ERROR: содержимое файла "
            "не определено как PDF."
        )

        return

    parser_started = (
        time.perf_counter()
    )

    try:
        parsed = (
            parse_pdf_content(
                raw_pdf
            )
        )

    except PdfParsingError as error:

        print(
            "ERROR: не удалось "
            "безопасно разобрать PDF:"
        )

        print(
            str(error)
        )

        return

    parser_seconds = (
        time.perf_counter()
        - parser_started
    )

    del raw_pdf

    print(
        "Страниц:",
        parsed.page_count,
    )

    print(
        "Страниц с текстом:",
        parsed.pages_with_text,
    )

    print(
        "Извлечено символов:",
        parsed.extracted_text_length,
    )

    print(
        "Есть извлекаемый текст:",
        parsed.has_extractable_text,
    )

    print(
        "Текст parser ограничен:",
        parsed.text_truncated,
    )

    print(
        "Ошибок извлечения текста:",
        parsed.text_extraction_error_count,
    )

    deep_started = (
        time.perf_counter()
    )

    deep_result = (
        analyze_document_with_deep_nlp(
            parsed.extracted_text
        )
    )

    deep_total_seconds = (
        time.perf_counter()
        - deep_started
    )

    del parsed

    print()

    print(
        "--- DEEP NLP ---"
    )

    print(
        "Status:",
        deep_result.status,
    )

    print(
        "Mode:",
        deep_result.mode,
    )

    print(
        "Model:",
        deep_result.model_name,
    )

    print(
        "Original text length:",
        deep_result.original_text_length,
    )

    print(
        "Candidate fragments:",
        deep_result.candidate_fragment_count,
    )

    print(
        "Selected fragments:",
        deep_result.selected_fragment_count,
    )

    print(
        "Selection limited:",
        deep_result.selection_limited,
    )

    print()

    print(
        "Document phishing score:",
        deep_result.phishing_probability,
    )

    print(
        "Document phishing percent:",
        deep_result.phishing_probability_percent,
    )

    print(
        "Strongest fragment score:",
        deep_result.strongest_fragment_probability,
    )

    print(
        "Strongest fragment percent:",
        (
            deep_result
            .strongest_fragment_probability_percent
        ),
    )

    print(
        "Phishing threshold:",
        deep_result.phishing_threshold,
    )

    print(
        "Strong fragment threshold:",
        deep_result.strong_fragment_threshold,
    )

    print(
        "Supporting fragments:",
        deep_result.supporting_fragment_count,
    )

    print(
        "Strong fragments:",
        deep_result.strong_fragment_count,
    )

    print(
        "Uncertain fragments:",
        deep_result.uncertain_fragment_count,
    )

    print(
        "Decision:",
        deep_result.decision,
    )

    print(
        "Deep risk score:",
        deep_result.risk_score,
    )

    print(
        "Predicted phishing:",
        deep_result.predicted_phishing,
    )

    print(
        "Aggregation:",
        deep_result.aggregation_method,
    )

    print(
        "Inference seconds:",
        round(
            deep_result.inference_seconds,
            2,
        ),
    )

    print(
        "Deep call total seconds:",
        round(
            deep_total_seconds,
            2,
        ),
    )

    print(
        "Message:",
        deep_result.message,
    )

    if deep_result.fragments:

        print()

        print(
            "--- SELECTED FRAGMENTS ---"
        )

        for index, fragment in enumerate(
            deep_result.fragments,
            start=1,
        ):

            print()

            print(
                f"Fragment #{index}"
            )

            print(
                "  Source:",
                fragment.source,
            )

            print(
                "  Position:",
                fragment.position_label,
            )

            print(
                "  Range:",
                (
                    f"{fragment.start}"
                    f".."
                    f"{fragment.end}"
                ),
            )

            print(
                "  Phishing:",
                (
                    f"{fragment.phishing_probability_percent}%"
                ),
            )

            print(
                "  Risk:",
                fragment.risk_score,
            )

            print(
                "  Predicted phishing:",
                fragment.predicted_phishing,
            )

    total_seconds = (
        time.perf_counter()
        - total_started
    )

    print()

    print(
        "--- TIMINGS ---"
    )

    print(
        "Read:",
        f"{read_seconds:.2f}s",
    )

    print(
        "Inspector:",
        f"{inspector_seconds:.2f}s",
    )

    print(
        "Parser:",
        f"{parser_seconds:.2f}s",
    )

    print(
        "Deep:",
        f"{deep_total_seconds:.2f}s",
    )

    print(
        "TOTAL:",
        f"{total_seconds:.2f}s",
    )


def parse_arguments():

    parser = argparse.ArgumentParser(
        description=(
            "Ручная privacy-safe "
            "проверка Deep NLP "
            "для PDF."
        )
    )

    parser.add_argument(
        "pdf_files",
        nargs="+",
        help=(
            "Пути к PDF-файлам."
        ),
    )

    return parser.parse_args()


def main() -> int:

    arguments = (
        parse_arguments()
    )

    for raw_path in (
        arguments.pdf_files
    ):

        pdf_path = Path(
            raw_path
        ).expanduser()

        try:
            analyze_pdf_path(
                pdf_path
            )

        except Exception as error:

            print_separator()

            print(
                "UNEXPECTED ERROR:"
            )

            print(
                f"{type(error).__name__}: "
                f"{error}"
            )

            return 1

    print_separator()

    print(
        "Deep PDF diagnostic completed."
    )

    return 0


if __name__ == "__main__":

    sys.exit(
        main()
    )