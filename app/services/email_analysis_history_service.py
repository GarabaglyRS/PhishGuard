from __future__ import annotations

import hashlib

from urllib.parse import (
    urlsplit,
    urlunsplit,
)

from sqlalchemy.orm import Session

from app.analyzers.email.header_rules import (
    normalize_registered_domain,
)
from app.analyzers.email.schemas import (
    EmailAnalysisResult,
)
from app.db.models.analysis import (
    EmailAnalysisRecord,
)


def hash_optional_text(
    value: str | None,
) -> str | None:
    """
    SHA-256 строки.

    Сам исходный текст после этого
    не требуется хранить.
    """

    if not value:
        return None

    return hashlib.sha256(
        value.encode(
            "utf-8"
        )
    ).hexdigest()


def extract_registered_domains(
    addresses,
) -> list[str]:
    """
    Сохраняет только зарегистрированные
    домены email-адресов.

    user@mail.example.com
    ->
    example.com
    """

    domains: set[str] = set()

    for item in addresses:
        domain = normalize_registered_domain(
            item.domain
        )

        if domain:
            domains.add(
                domain
            )

    return sorted(
        domains
    )


def build_safe_email_url(
    normalized_url: str,
) -> str:
    """
    Удаляет из URL:

    - userinfo;
    - path;
    - query;
    - fragment.

    В истории остаётся только
    scheme + host + port + /.
    """

    try:
        parsed = urlsplit(
            normalized_url
        )

    except ValueError:
        return ""

    if (
        not parsed.scheme
        or not parsed.hostname
    ):
        return ""

    hostname = (
        parsed.hostname
        .lower()
    )

    if ":" in hostname:
        hostname = (
            f"[{hostname}]"
        )

    netloc = hostname

    try:
        if parsed.port is not None:
            netloc = (
                f"{netloc}:"
                f"{parsed.port}"
            )

    except ValueError:
        pass

    return urlunsplit(
        (
            parsed.scheme.lower(),
            netloc,
            "/",
            "",
            "",
        )
    )


def sanitize_email_evidence(
    evidence,
) -> list[dict]:
    """
    Не сохраняет description,
    matched fragments и другие поля,
    которые потенциально могут
    содержать пользовательские данные.
    """

    return [
        {
            "code": item.code,
            "category": item.category,
            "title": item.title,
            "score": item.score,
            "severity": item.severity,
        }
        for item in evidence
    ]


def build_safe_url_results(
    result: EmailAnalysisResult,
) -> list[dict]:
    """
    Формирует безопасное представление
    URL для истории EML.
    """

    safe_results: list[dict] = []

    for item in result.urls:
        safe_results.append(
            {
                "safe_url": (
                    build_safe_email_url(
                        item.normalized_url
                    )
                ),

                "hostname": (
                    item.hostname
                ),

                "registered_domain": (
                    item.registered_domain
                ),

                "score": (
                    item.score
                ),

                "risk_level": (
                    item.risk_level
                ),

                "verdict": (
                    item.verdict
                ),

                "ml_probability_percent": (
                    item.ml_probability_percent
                ),

                "threat_intelligence_matched": (
                    item
                    .threat_intelligence_matched
                ),

                "evidence_codes": list(
                    item.evidence_codes
                    or []
                ),
            }
        )

    return safe_results


def build_safe_attachment_results(
    result: EmailAnalysisResult,
) -> list[dict]:
    """
    Сохраняет метаданные вложений
    и privacy-safe краткий результат
    PDF Analyzer.

    Имя файла, содержимое PDF,
    извлечённый текст и полные URL
    не сохраняются.
    """

    pdf_results_by_sha256 = {
        pdf.inspection.sha256: pdf
        for pdf
        in result.pdf_attachment_analyses
    }

    safe_results: list[
        dict
    ] = []

    for item in result.attachments:

        stored_item = {
            "extension": (
                item.extension
            ),

            "content_type": (
                item.content_type
            ),

            "size_bytes": (
                item.size_bytes
            ),

            "sha256": (
                item.sha256
            ),
        }

        pdf_result = (
            pdf_results_by_sha256
            .get(
                item.sha256
            )
        )

        if pdf_result is not None:

            stored_item[
                "pdf_analysis"
            ] = {
                "score": (
                    pdf_result.score
                ),

                "risk_level": (
                    pdf_result.risk_level
                ),

                "structural_score": (
                    pdf_result
                    .structural_score
                ),

                "text_score": (
                    pdf_result.text_score
                ),

                "url_score": (
                    pdf_result.url_score
                ),

                "page_count": (
                    pdf_result.page_count
                ),

                "analysis_limited": (
                    pdf_result
                    .analysis_limited
                ),

                "has_javascript": (
                    pdf_result
                    .has_javascript
                ),

                "has_launch_action": (
                    pdf_result
                    .has_launch_action
                ),

                "embedded_file_count": (
                    pdf_result
                    .embedded_file_count
                ),

                "url_count": (
                    pdf_result.url_count
                ),
            }

        safe_results.append(
            stored_item
        )

    return safe_results


def save_email_analysis(
    *,
    result: EmailAnalysisResult,
    database: Session,
) -> EmailAnalysisRecord:
    """
    Сохраняет безопасную часть
    результата Email Analyzer.
    """

    text_analysis = (
        result.text_analysis
    )

    text_heuristic_score = 0

    text_nlp_status = None

    text_nlp_score = 0

    text_nlp_phishing_score = None

    text_evidence: list[dict] = []

    nlp_categories: list[dict] = []

    if text_analysis is not None:
        text_heuristic_score = (
            text_analysis.text_score
        )

        text_nlp_status = (
            text_analysis
            .nlp_analysis
            .status
        )

        text_nlp_score = (
            text_analysis.nlp_score
        )

        text_nlp_phishing_score = (
            text_analysis
            .nlp_analysis
            .phishing_probability
        )

        text_evidence = (
            sanitize_email_evidence(
                text_analysis.evidence
            )
        )

        nlp_categories = [
            {
                "code": item.code,
                "label": item.label,
                "score": item.score,
                "score_percent": (
                    item.score_percent
                ),
                "detected": (
                    item.detected
                ),
            }
            for item
            in (
                text_analysis
                .nlp_analysis
                .categories
            )
        ]

    verdict = getattr(
        result.verdict,
        "value",
        str(result.verdict),
    )

    record = EmailAnalysisRecord(
        eml_sha256=(
            result.eml_sha256
        ),

        subject_sha256=(
            hash_optional_text(
                result.subject
            )
        ),

        subject_length=len(
            result.subject
            or ""
        ),

        sender_domains=(
            extract_registered_domains(
                result.from_addresses
            )
        ),

        reply_to_domains=(
            extract_registered_domains(
                result.reply_to_addresses
            )
        ),

        return_path_domains=(
            extract_registered_domains(
                result.return_path_addresses
            )
        ),

        spf_results=list(
            result
            .authentication
            .spf_results
        ),

        dkim_results=list(
            result
            .authentication
            .dkim_results
        ),

        dmarc_results=list(
            result
            .authentication
            .dmarc_results
        ),

        received_header_count=(
            result.received_header_count
        ),

        header_score=(
            result.header_score
        ),

        text_score=(
            result.text_score
        ),

        text_heuristic_score=(
            text_heuristic_score
        ),

        text_nlp_status=(
            text_nlp_status
        ),

        text_nlp_score=(
            text_nlp_score
        ),

        text_nlp_phishing_score=(
            text_nlp_phishing_score
        ),

        url_score=(
            result.url_score
        ),

        has_urls=(
            result.has_urls
        ),

        url_count=(
            result.url_count
        ),

        attachment_score=(
            result.attachment_score
        ),

        has_attachments=(
            result.attachment_count
            > 0
        ),

        attachment_count=(
            result.attachment_count
        ),

        final_score=(
            result.score
        ),

        risk_level=(
            result.risk_level
        ),

        verdict=(
            verdict
        ),

        analyzer_version=(
            result.analyzer_version
        ),

        header_evidence=(
            sanitize_email_evidence(
                result.header_evidence
            )
        ),

        text_evidence=(
            text_evidence
        ),

        nlp_categories=(
            nlp_categories
        ),

        url_results=(
            build_safe_url_results(
                result
            )
        ),

        attachment_results=(
            build_safe_attachment_results(
                result
            )
        ),

        attachment_evidence=(
            sanitize_email_evidence(
                result.attachment_evidence
            )
        ),
    )

    database.add(
        record
    )

    database.commit()

    database.refresh(
        record
    )

    return record