from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    Integer,
    JSON,
    String,
)
from sqlalchemy.orm import (
    Mapped,
    mapped_column,
)

from app.db.base import Base


def create_analysis_id() -> str:
    """
    Создаёт уникальный идентификатор анализа.
    """

    return str(
        uuid4()
    )


def utc_now() -> datetime:
    """
    Возвращает текущее время в UTC.
    """

    return datetime.now(
        timezone.utc
    )


class UrlAnalysisRecord(Base):
    """
    История одного выполненного URL-анализа.

    Исходный URL целиком не сохраняется:
    параметры, токены и пользовательские данные
    могут быть конфиденциальными.
    """

    __tablename__ = "url_analyses"

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=create_analysis_id,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
        index=True,
    )

    # Безопасное представление:
    # схема + hostname + порт.
    safe_url: Mapped[str] = mapped_column(
        String(600),
        nullable=False,
    )

    # SHA-256 позволяет сопоставлять повторные
    # проверки, не сохраняя полный URL.
    url_sha256: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        index=True,
    )

    hostname: Mapped[str] = mapped_column(
        String(253),
        nullable=False,
        index=True,
    )

    registered_domain: Mapped[str] = mapped_column(
        String(253),
        nullable=False,
        index=True,
    )

    heuristic_score: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    ml_status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
    )

    ml_model_name: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )

    ml_probability: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
    )

    threat_intelligence_status: Mapped[str] = (
        mapped_column(
            String(30),
            nullable=False,
        )
    )

    threat_intelligence_matched: Mapped[bool] = (
        mapped_column(
            Boolean,
            nullable=False,
            default=False,
        )
    )

    threat_intelligence_score: Mapped[
        int | None
    ] = mapped_column(
        Integer,
        nullable=True,
    )

    score_before_trust: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    trust_adjustment: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    final_score: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    risk_level: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        index=True,
    )

    verdict: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
    )

    analyzer_version: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    evidence: Mapped[
        list[dict[str, Any]]
    ] = mapped_column(
        JSON,
        nullable=False,
        default=list,
    )

    trust_signals: Mapped[
        list[dict[str, Any]]
    ] = mapped_column(
        JSON,
        nullable=False,
        default=list,
    )

    threat_intelligence_providers: Mapped[
        dict[str, str]
    ] = mapped_column(
        JSON,
        nullable=False,
        default=dict,
    )

class TextAnalysisRecord(Base):
    """
    История текстового анализа.

    Полный исходный текст не сохраняется.
    """

    __tablename__ = "text_analyses"

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=create_analysis_id,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
        index=True,
    )

    text_sha256: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        index=True,
    )

    text_length: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    word_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    heuristic_score: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    nlp_status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
    )

    nlp_model_name: Mapped[str | None] = (
        mapped_column(
            String(200),
            nullable=True,
        )
    )

    nlp_phishing_probability: Mapped[
        float | None
    ] = mapped_column(
        Float,
        nullable=True,
    )

    nlp_score: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    has_urls: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        index=True,
    )

    extracted_url_count: Mapped[int] = (
        mapped_column(
            Integer,
            nullable=False,
        )
    )

    max_url_score: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    final_score: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    risk_level: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        index=True,
    )

    verdict: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
    )

    analyzer_version: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    evidence: Mapped[
        list[dict[str, Any]]
    ] = mapped_column(
        JSON,
        nullable=False,
        default=list,
    )

    nlp_categories: Mapped[
        list[dict[str, Any]]
    ] = mapped_column(
        JSON,
        nullable=False,
        default=list,
    )

    url_results: Mapped[
        list[dict[str, Any]]
    ] = mapped_column(
        JSON,
        nullable=False,
        default=list,
    )

class EmailAnalysisRecord(Base):
    """
    Сохранённый результат анализа EML.

    Исходный EML, тело письма и полные
    email-адреса не сохраняются.
    """

    __tablename__ = "email_analyses"

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=create_analysis_id,
    )

    created_at: Mapped[Any] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        index=True,
    )

    eml_sha256: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        index=True,
    )

    subject_sha256: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
    )

    subject_length: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    sender_domains: Mapped[list] = mapped_column(
        JSON,
        nullable=False,
        default=list,
    )

    reply_to_domains: Mapped[list] = mapped_column(
        JSON,
        nullable=False,
        default=list,
    )

    return_path_domains: Mapped[list] = mapped_column(
        JSON,
        nullable=False,
        default=list,
    )

    spf_results: Mapped[list] = mapped_column(
        JSON,
        nullable=False,
        default=list,
    )

    dkim_results: Mapped[list] = mapped_column(
        JSON,
        nullable=False,
        default=list,
    )

    dmarc_results: Mapped[list] = mapped_column(
        JSON,
        nullable=False,
        default=list,
    )

    received_header_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    header_score: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    text_score: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    text_heuristic_score: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    text_nlp_status: Mapped[str | None] = mapped_column(
        String(20),
        nullable=True,
    )

    text_nlp_score: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    text_nlp_phishing_score: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
    )

    url_score: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    has_urls: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        index=True,
    )

    url_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    attachment_score: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    has_attachments: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        index=True,
    )

    attachment_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    final_score: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    risk_level: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        index=True,
    )

    verdict: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
    )

    analyzer_version: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    header_evidence: Mapped[list] = mapped_column(
        JSON,
        nullable=False,
        default=list,
    )

    text_evidence: Mapped[list] = mapped_column(
        JSON,
        nullable=False,
        default=list,
    )

    nlp_categories: Mapped[list] = mapped_column(
        JSON,
        nullable=False,
        default=list,
    )

    url_results: Mapped[list] = mapped_column(
        JSON,
        nullable=False,
        default=list,
    )

    attachment_results: Mapped[list] = mapped_column(
        JSON,
        nullable=False,
        default=list,
    )

    attachment_evidence: Mapped[list] = mapped_column(
        JSON,
        nullable=False,
        default=list,
    )

class FileAnalysisRecord(Base):
    """
    Безопасно сохранённый результат
    анализа файла.

    Исходный файл, имя файла и
    извлечённый текст не сохраняются.
    """

    __tablename__ = "file_analyses"

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=create_analysis_id,
    )

    created_at: Mapped[Any] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        index=True,
    )

    file_sha256: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        index=True,
    )

    detected_type: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        index=True,
    )

    extension: Mapped[str | None] = mapped_column(
        String(20),
        nullable=True,
    )

    size_bytes: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    extension_matches_content: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
    )

    page_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    extracted_text_length: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    has_extractable_text: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
    )

    analysis_limited: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
    )

    has_javascript: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
    )

    has_open_action: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
    )

    has_additional_actions: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
    )

    has_launch_action: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
    )

    embedded_file_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    structural_score: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    text_score: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    text_heuristic_score: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    text_nlp_status: Mapped[str | None] = mapped_column(
        String(20),
        nullable=True,
    )

    text_nlp_score: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    text_nlp_phishing_probability: Mapped[
        float | None
    ] = mapped_column(
        Float,
        nullable=True,
    )

    url_score: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    has_urls: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        index=True,
    )

    url_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    final_score: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    risk_level: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        index=True,
    )

    verdict: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
    )

    analyzer_version: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    structural_evidence: Mapped[list] = mapped_column(
        JSON,
        nullable=False,
        default=list,
    )

    text_evidence: Mapped[list] = mapped_column(
        JSON,
        nullable=False,
        default=list,
    )

    nlp_categories: Mapped[list] = mapped_column(
        JSON,
        nullable=False,
        default=list,
    )

    url_results: Mapped[list] = mapped_column(
        JSON,
        nullable=False,
        default=list,
    )

class AnalysisJobRecord(Base):
    """
    Пользовательское задание анализа.

    Исходный URL, текст, EML или файл
    здесь не сохраняются.
    """

    __tablename__ = "analysis_jobs"

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=create_analysis_id,
    )

    owner_session_id: Mapped[str] = mapped_column(
        String(36),
        nullable=False,
        index=True,
    )

    analysis_type: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        index=True,
    )

    mode: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="fast",
    )

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="queued",
        index=True,
    )

    progress: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    current_stage: Mapped[str] = mapped_column(
        String(200),
        nullable=False,
        default="Задание создано",
    )

    result_record_id: Mapped[str | None] = mapped_column(
        String(36),
        nullable=True,
        index=True,
    )

    result_score: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    result_risk_level: Mapped[str | None] = mapped_column(
        String(20),
        nullable=True,
    )

    parent_job_id: Mapped[str | None] = mapped_column(
        String(36),
        nullable=True,
        index=True,
    )

    error_message: Mapped[str | None] = mapped_column(
        String(500),
        nullable=True,
    )

    created_at: Mapped[Any] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        index=True,
    )

    updated_at: Mapped[Any] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        onupdate=utc_now,
    )

    completed_at: Mapped[Any | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )