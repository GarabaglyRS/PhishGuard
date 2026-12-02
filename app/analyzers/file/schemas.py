from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


DetectedFileType = Literal[
    "pdf",
    "docx",
    "xlsx",
]


class FileEvidence(BaseModel):
    """
    Один объяснимый признак,
    обнаруженный при статической
    проверке файла.
    """

    code: str

    category: Literal[
    "format",
    "package",
    "macro",
    "pdf_structure",
]

    title: str

    description: str

    score: int = Field(
        ge=0,
        le=100,
    )

    severity: Literal[
        "low",
        "medium",
        "high",
    ]


class FileInspectionResult(BaseModel):
    """
    Результат безопасной первичной
    проверки файла.

    На этом этапе содержимое документа
    ещё не анализируется семантически.
    """

    safe_filename: str

    extension: str | None

    detected_type: DetectedFileType

    size_bytes: int = Field(
        ge=0
    )

    sha256: str

    extension_matches_content: bool

    is_zip_based: bool

    zip_entry_count: int | None = None

    zip_uncompressed_size: int | None = None

    has_macros: bool

    static_score: int = Field(
        ge=0,
        le=100,
    )

    risk_level: Literal[
        "low",
        "medium",
        "high",
    ]

    evidence: list[
        FileEvidence
    ] = Field(
        default_factory=list
    )

    inspector_version: str = (
        "file-inspector-1.0"
    )