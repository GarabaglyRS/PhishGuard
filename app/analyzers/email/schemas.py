from __future__ import annotations

from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field

from app.analyzers.text.schemas import (
    EmbeddedUrlAnalysis,
    TextAnalysisResult,
)

from app.analyzers.file.pdf_schemas import (
    PdfAnalysisResult,
)

class EmailVerdict(
    str,
    Enum,
):
    """
    Итоговый вердикт анализа письма.
    """

    LEGITIMATE = "LEGITIMATE"
    SUSPICIOUS = "SUSPICIOUS"
    PHISHING = "PHISHING"


class ParsedEmailAddress(BaseModel):
    """
    Один адрес электронной почты.
    """

    display_name: str | None = None

    address: str

    domain: str | None = None


class EmailAuthenticationSummary(BaseModel):
    """
    Результаты аутентификации,
    присутствующие в заголовках EML.

    Они не являются независимо
    выполненной проверкой.
    """

    spf_results: list[str] = Field(
        default_factory=list
    )

    dkim_results: list[str] = Field(
        default_factory=list
    )

    dmarc_results: list[str] = Field(
        default_factory=list
    )

    authentication_results_headers: list[str] = Field(
        default_factory=list
    )

    received_spf_headers: list[str] = Field(
        default_factory=list
    )

    source_note: str = (
        "Результаты получены из заголовков "
        "загруженного EML и не являются "
        "независимой SPF/DKIM/DMARC-проверкой."
    )


class EmailAttachmentInfo(BaseModel):
    """
    Метаданные вложения.
    """

    filename: str | None = None

    safe_filename: str

    extension: str | None = None

    content_type: str

    content_disposition: str | None = None

    size_bytes: int = Field(
        ge=0
    )

    sha256: str


class ParsedEmailMessage(BaseModel):
    """
    Результат безопасного разбора EML.
    """

    subject: str

    from_addresses: list[
        ParsedEmailAddress
    ] = Field(
        default_factory=list
    )

    to_addresses: list[
        ParsedEmailAddress
    ] = Field(
        default_factory=list
    )

    cc_addresses: list[
        ParsedEmailAddress
    ] = Field(
        default_factory=list
    )

    reply_to_addresses: list[
        ParsedEmailAddress
    ] = Field(
        default_factory=list
    )

    return_path_addresses: list[
        ParsedEmailAddress
    ] = Field(
        default_factory=list
    )

    message_id: str | None = None

    date_header: str | None = None

    body_text: str

    has_plain_text: bool

    has_html: bool

    body_truncated: bool

    html_links: list[str] = Field(
        default_factory=list
    )

    authentication: EmailAuthenticationSummary

    received_header_count: int = Field(
        ge=0
    )

    attachment_count: int = Field(
        ge=0
    )

    attachments: list[
        EmailAttachmentInfo
    ] = Field(
        default_factory=list
    )

    parser_version: str = (
        "eml-parser-1.0"
    )


class EmailEvidence(BaseModel):
    """
    Один объяснимый признак
    риска электронной почты.
    """

    code: str

    category: Literal[
        "identity",
        "authentication",
        "attachment",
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


class EmailAnalysisResult(BaseModel):
    """
    Итоговый анализ EML.
    """

    analysis_id: str | None = None

    eml_sha256: str

    subject: str

    from_addresses: list[
        ParsedEmailAddress
    ] = Field(
        default_factory=list
    )

    to_addresses: list[
        ParsedEmailAddress
    ] = Field(
        default_factory=list
    )

    cc_addresses: list[
        ParsedEmailAddress
    ] = Field(
        default_factory=list
    )

    reply_to_addresses: list[
        ParsedEmailAddress
    ] = Field(
        default_factory=list
    )

    return_path_addresses: list[
        ParsedEmailAddress
    ] = Field(
        default_factory=list
    )

    message_id: str | None = None

    date_header: str | None = None

    authentication: EmailAuthenticationSummary

    received_header_count: int = Field(
        ge=0
    )

    header_score: int = Field(
        ge=0,
        le=100,
    )

    text_score: int = Field(
        ge=0,
        le=100,
    )

    url_score: int = Field(
        ge=0,
        le=100,
    )

    attachment_score: int = Field(
        ge=0,
        le=100,
    )

    score: int = Field(
        ge=0,
        le=100,
    )

    risk_level: Literal[
        "low",
        "medium",
        "high",
    ]

    verdict: EmailVerdict

    summary: str

    header_evidence: list[
        EmailEvidence
    ] = Field(
        default_factory=list
    )

    attachment_evidence: list[
        EmailEvidence
    ] = Field(
        default_factory=list
    )

    text_analysis: (
        TextAnalysisResult
        | None
    ) = None

    urls: list[
        EmbeddedUrlAnalysis
    ] = Field(
        default_factory=list
    )

    has_urls: bool

    url_count: int = Field(
        ge=0
    )

    attachments: list[
        EmailAttachmentInfo
    ] = Field(
        default_factory=list
    )
    pdf_attachment_analyses: list[
    PdfAnalysisResult
    ] = Field(
        default_factory=list
    )

    pdf_attachment_count: int = Field(
        ge=0,
        default=0,
    )

    attachment_count: int = Field(
        ge=0
    )

    analyzer_version: str = (
        "email-header-text-url-2.0"
    )