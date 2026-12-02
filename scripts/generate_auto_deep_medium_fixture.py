from __future__ import annotations

import json
import sys

from pathlib import Path

from pypdf import PdfWriter
from pypdf.generic import (
    DecodedStreamObject,
    DictionaryObject,
    NameObject,
)


PROJECT_ROOT = (
    Path(__file__)
    .resolve()
    .parents[1]
)

FIXTURE_DIR = (
    PROJECT_ROOT
    / "collector_stub"
    / "fixtures"
    / "messenger"
)

PDF_PATH = (
    FIXTURE_DIR
    / "auto_deep_medium.pdf"
)

JSON_PATH = (
    FIXTURE_DIR
    / "auto_deep_medium_pdf.json"
)


PAGE_TEXT = (
    "Internal department report for September 2026. "
    "Project status and meeting notes. "
    "Documentation was reviewed and the schedule was updated."
)


EMBEDDED_FILENAME = (
    "embedded_note.txt"
)

EMBEDDED_CONTENT = (
    b"Synthetic benign embedded attachment "
    b"for the automatic Deep demo.\n"
)


def _pdf_escape_text(
    value: str,
) -> bytes:
    """
    Экранирует строку для простого
    PDF literal string.
    """

    escaped = (
        value
        .replace(
            "\\",
            "\\\\",
        )
        .replace(
            "(",
            "\\(",
        )
        .replace(
            ")",
            "\\)",
        )
    )

    return escaped.encode(
        "latin-1"
    )


def build_pdf() -> None:
    """
    Создаёт небольшой валидный PDF:

    - одна страница;
    - нейтральный извлекаемый текст;
    - один embedded TXT-файл;
    - нет JavaScript;
    - нет Launch action;
    - нет URL annotations.

    Embedded file специально нужен,
    потому что по текущим правилам
    PDF он формирует structural_score = 25.
    """

    FIXTURE_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    writer = PdfWriter()

    page = writer.add_blank_page(
        width=595,
        height=842,
    )

    font = DictionaryObject(
        {
            NameObject(
                "/Type"
            ): NameObject(
                "/Font"
            ),

            NameObject(
                "/Subtype"
            ): NameObject(
                "/Type1"
            ),

            NameObject(
                "/BaseFont"
            ): NameObject(
                "/Helvetica"
            ),
        }
    )

    font_ref = (
        writer._add_object(
            font
        )
    )

    page[
        NameObject(
            "/Resources"
        )
    ] = DictionaryObject(
        {
            NameObject(
                "/Font"
            ): DictionaryObject(
                {
                    NameObject(
                        "/F1"
                    ): font_ref,
                }
            ),
        }
    )

    content = (
        DecodedStreamObject()
    )

    content.set_data(
        b"BT\n"
        b"/F1 12 Tf\n"
        b"72 760 Td\n"
        b"("
        + _pdf_escape_text(
            PAGE_TEXT
        )
        + b") Tj\n"
        b"ET\n"
    )

    page[
        NameObject(
            "/Contents"
        )
    ] = writer._add_object(
        content
    )

    writer.add_attachment(
        EMBEDDED_FILENAME,
        EMBEDDED_CONTENT,
    )

    writer.add_metadata(
        {
            "/Title": (
                "Automatic Deep MEDIUM fixture"
            ),

            "/Author": (
                "Collector Stub"
            ),

            "/Subject": (
                "Synthetic PDF fixture "
                "for automatic Fast to Deep escalation"
            ),
        }
    )

    with PDF_PATH.open(
        "wb"
    ) as stream:

        writer.write(
            stream
        )


def build_messenger_fixture() -> None:
    """
    Создаёт новый Messenger scenario.

    Уже существующий
    known_colleague_attachment
    не изменяется.
    """

    event = {
        "message_id": (
            "msg-auto-deep-medium-001"
        ),

        "source_system": (
            "messenger_demo"
        ),

        "timestamp": (
            "2026-09-27T18:30:00+03:00"
        ),

        "sender": {
            "id": (
                "employee-142"
            ),

            "is_external": False,
        },

        "recipients": [
            {
                "id": (
                    "employee-088"
                ),
            }
        ],

        "conversation": {
            "conversation_id": (
                "chat-auto-deep-medium-001"
            ),

            "previous_interaction_count": 84,

            "days_since_last_interaction": 1,

            "is_group_chat": False,
        },

        "text": (
            "Привет, посмотри, пожалуйста, "
            "документ во вложении."
        ),

        "attachments": [
            {
                "filename": (
                    PDF_PATH.name
                ),

                "type": "pdf",

                "content_type": (
                    "application/pdf"
                ),
            }
        ],
    }

    JSON_PATH.write_text(
        (
            json.dumps(
                event,
                ensure_ascii=False,
                indent=2,
            )
            + "\n"
        ),

        encoding="utf-8",
    )


def verify_pdf_structure() -> None:
    """
    Проверяет созданный fixture
    тем же PDF parser и теми же
    structural rules, которые
    использует приложение.

    MiniLM и Deep NLP здесь
    ещё не запускаются.
    """

    if (
        str(
            PROJECT_ROOT
        )
        not in sys.path
    ):
        sys.path.insert(
            0,
            str(
                PROJECT_ROOT
            ),
        )

    from app.analyzers.file.pdf_parser import (
        parse_pdf_content,
    )

    from app.analyzers.file.pdf_rules import (
        evaluate_pdf_structure,
    )

    raw_pdf = (
        PDF_PATH.read_bytes()
    )

    parsed = (
        parse_pdf_content(
            raw_pdf
        )
    )

    evidence = (
        evaluate_pdf_structure(
            parsed
        )
    )

    structural_score = sum(
        item.score
        for item
        in evidence
    )

    if (
        parsed.embedded_file_count
        != 1
    ):
        raise RuntimeError(
            "Fixture verification failed: "
            "expected exactly one "
            "embedded file."
        )

    if parsed.has_javascript:
        raise RuntimeError(
            "Fixture verification failed: "
            "JavaScript must be absent."
        )

    if parsed.has_launch_action:
        raise RuntimeError(
            "Fixture verification failed: "
            "Launch action must be absent."
        )

    if parsed.annotation_urls:
        raise RuntimeError(
            "Fixture verification failed: "
            "URL annotations must be absent."
        )

    if (
        not parsed.has_extractable_text
    ):
        raise RuntimeError(
            "Fixture verification failed: "
            "extractable text is required "
            "for Deep NLP."
        )

    if structural_score != 25:
        raise RuntimeError(
            "Fixture verification failed: "
            "expected structural score 25, "
            f"got {structural_score}."
        )

    print(
        "Fixture created successfully."
    )

    print(
        f"PDF:  {PDF_PATH}"
    )

    print(
        f"JSON: {JSON_PATH}"
    )

    print()

    print(
        "Structural verification:"
    )

    print(
        "  embedded_file_count = "
        f"{parsed.embedded_file_count}"
    )

    print(
        "  has_javascript      = "
        f"{parsed.has_javascript}"
    )

    print(
        "  has_launch_action   = "
        f"{parsed.has_launch_action}"
    )

    print(
        "  annotation_urls     = "
        f"{len(parsed.annotation_urls)}"
    )

    print(
        "  has_extractable_text= "
        f"{parsed.has_extractable_text}"
    )

    print(
        "  structural_score    = "
        f"{structural_score}"
    )

    print()

    print(
        "Expected next live step:"
    )

    print(
        "  Routing >= 30 -> "
        "PDF Fast -> "
        "MEDIUM candidate -> "
        "Auto Deep Policy"
    )


def main() -> None:
    build_pdf()

    build_messenger_fixture()

    verify_pdf_structure()


if __name__ == "__main__":
    main()
