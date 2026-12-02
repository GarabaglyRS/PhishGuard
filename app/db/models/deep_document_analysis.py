from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
)
from sqlalchemy.orm import (
    Mapped,
    mapped_column,
)

from app.db.base import Base
from app.db.models.analysis import (
    create_analysis_id,
    utc_now,
)


class DeepDocumentAnalysisRecord(Base):
    """
    Отдельный privacy-safe результат Deep.

    Исходный документ, его имя и извлечённый
    текст здесь не сохраняются.
    """

    __tablename__ = "deep_document_analyses"

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=create_analysis_id,
    )

    job_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("analysis_jobs.id"),
        unique=True,
        nullable=False,
        index=True,
    )

    parent_job_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("analysis_jobs.id"),
        nullable=False,
        index=True,
    )

    source_analysis_type: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
    )

    source_record_id: Mapped[str] = mapped_column(
        String(36),
        nullable=False,
        index=True,
    )

    file_sha256: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        index=True,
    )

    source_size_bytes: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
        index=True,
    )

    analyzer_version: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    model_name: Mapped[str | None] = mapped_column(
        String(200),
        nullable=True,
    )

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
    )

    decision: Mapped[str | None] = mapped_column(
        String(30),
        nullable=True,
    )

    risk_score: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    document_phishing_probability: Mapped[
        float | None
    ] = mapped_column(
        Float,
        nullable=True,
    )

    strongest_fragment_probability: Mapped[
        float | None
    ] = mapped_column(
        Float,
        nullable=True,
    )

    phishing_threshold: Mapped[float | None] = (
        mapped_column(
            Float,
            nullable=True,
        )
    )

    strong_fragment_threshold: Mapped[float | None] = (
        mapped_column(
            Float,
            nullable=True,
        )
    )

    aggregation_method: Mapped[str | None] = (
        mapped_column(
            String(100),
            nullable=True,
        )
    )

    supporting_fragment_count: Mapped[int] = (
        mapped_column(
            Integer,
            nullable=False,
            default=0,
        )
    )

    strong_fragment_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    uncertain_fragment_count: Mapped[int] = (
        mapped_column(
            Integer,
            nullable=False,
            default=0,
        )
    )

    candidate_fragment_count: Mapped[int] = (
        mapped_column(
            Integer,
            nullable=False,
            default=0,
        )
    )

    selected_fragment_count: Mapped[int] = (
        mapped_column(
            Integer,
            nullable=False,
            default=0,
        )
    )

    selection_limited: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
    )

    analysis_limited: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
    )

    page_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    pages_with_text: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    extracted_text_length: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    text_truncated: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
    )

    text_extraction_error_count: Mapped[int] = (
        mapped_column(
            Integer,
            nullable=False,
            default=0,
        )
    )

    fragment_results: Mapped[
        list[dict[str, Any]]
    ] = mapped_column(
        JSON,
        nullable=False,
        default=list,
    )

    inference_seconds: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        default=0.0,
    )

    total_seconds: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        default=0.0,
    )