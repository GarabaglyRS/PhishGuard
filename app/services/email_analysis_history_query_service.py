from __future__ import annotations

import math

from sqlalchemy import (
    func,
    select,
)
from sqlalchemy.orm import Session

from app.db.models.analysis import (
    EmailAnalysisRecord,
)
from app.schemas.email_analysis_history import (
    EmailAnalysisHistoryDetail,
    EmailAnalysisHistoryItem,
    EmailAnalysisHistoryPage,
)


def record_to_history_item(
    record: EmailAnalysisRecord,
) -> EmailAnalysisHistoryItem:
    return EmailAnalysisHistoryItem(
        id=record.id,

        created_at=record.created_at,

        sender_domains=list(
            record.sender_domains
            or []
        ),

        header_score=(
            record.header_score
        ),

        text_score=(
            record.text_score
        ),

        url_score=(
            record.url_score
        ),

        attachment_score=(
            record.attachment_score
        ),

        final_score=(
            record.final_score
        ),

        risk_level=(
            record.risk_level
        ),

        verdict=(
            record.verdict
        ),

        has_urls=(
            record.has_urls
        ),

        url_count=(
            record.url_count
        ),

        has_attachments=(
            record.has_attachments
        ),

        attachment_count=(
            record.attachment_count
        ),
    )


def record_to_history_detail(
    record: EmailAnalysisRecord,
) -> EmailAnalysisHistoryDetail:
    return EmailAnalysisHistoryDetail(
        id=record.id,

        created_at=record.created_at,

        eml_sha256=(
            record.eml_sha256
        ),

        subject_sha256=(
            record.subject_sha256
        ),

        subject_length=(
            record.subject_length
        ),

        sender_domains=list(
            record.sender_domains
            or []
        ),

        reply_to_domains=list(
            record.reply_to_domains
            or []
        ),

        return_path_domains=list(
            record.return_path_domains
            or []
        ),

        spf_results=list(
            record.spf_results
            or []
        ),

        dkim_results=list(
            record.dkim_results
            or []
        ),

        dmarc_results=list(
            record.dmarc_results
            or []
        ),

        received_header_count=(
            record.received_header_count
        ),

        header_score=(
            record.header_score
        ),

        text_score=(
            record.text_score
        ),

        text_heuristic_score=(
            record.text_heuristic_score
        ),

        text_nlp_status=(
            record.text_nlp_status
        ),

        text_nlp_score=(
            record.text_nlp_score
        ),

        text_nlp_phishing_score=(
            record.text_nlp_phishing_score
        ),

        url_score=(
            record.url_score
        ),

        has_urls=(
            record.has_urls
        ),

        url_count=(
            record.url_count
        ),

        attachment_score=(
            record.attachment_score
        ),

        has_attachments=(
            record.has_attachments
        ),

        attachment_count=(
            record.attachment_count
        ),

        final_score=(
            record.final_score
        ),

        risk_level=(
            record.risk_level
        ),

        verdict=(
            record.verdict
        ),

        analyzer_version=(
            record.analyzer_version
        ),

        header_evidence=list(
            record.header_evidence
            or []
        ),

        text_evidence=list(
            record.text_evidence
            or []
        ),

        nlp_categories=list(
            record.nlp_categories
            or []
        ),

        url_results=list(
            record.url_results
            or []
        ),

        attachment_results=list(
            record.attachment_results
            or []
        ),

        attachment_evidence=list(
            record.attachment_evidence
            or []
        ),
    )


def list_email_analyses(
    *,
    database: Session,
    page: int = 1,
    page_size: int = 20,
    risk_level: str | None = None,
    has_urls: bool | None = None,
    has_attachments: bool | None = None,
) -> EmailAnalysisHistoryPage:
    page = max(
        page,
        1,
    )

    page_size = max(
        1,
        min(
            page_size,
            100,
        ),
    )

    conditions = []

    if risk_level in {
        "low",
        "medium",
        "high",
    }:
        conditions.append(
            EmailAnalysisRecord.risk_level
            == risk_level
        )

    if has_urls is not None:
        conditions.append(
            EmailAnalysisRecord.has_urls
            == has_urls
        )

    if has_attachments is not None:
        conditions.append(
            EmailAnalysisRecord.has_attachments
            == has_attachments
        )

    count_statement = select(
        func.count(
            EmailAnalysisRecord.id
        )
    )

    if conditions:
        count_statement = (
            count_statement.where(
                *conditions
            )
        )

    total_items = int(
        database.execute(
            count_statement
        ).scalar_one()
        or 0
    )

    total_pages = max(
        1,
        math.ceil(
            total_items
            / page_size
        ),
    )

    current_page = min(
        page,
        total_pages,
    )

    statement = (
        select(
            EmailAnalysisRecord
        )
        .order_by(
            EmailAnalysisRecord
            .created_at
            .desc(),
            EmailAnalysisRecord
            .id
            .desc(),
        )
    )

    if conditions:
        statement = statement.where(
            *conditions
        )

    statement = (
        statement
        .offset(
            (
                current_page - 1
            )
            * page_size
        )
        .limit(
            page_size
        )
    )

    records = (
        database.execute(
            statement
        )
        .scalars()
        .all()
    )

    return EmailAnalysisHistoryPage(
        items=[
            record_to_history_item(
                record
            )
            for record
            in records
        ],

        page=current_page,

        page_size=page_size,

        total_items=total_items,

        total_pages=total_pages,
    )


def get_email_analysis_by_id(
    *,
    database: Session,
    analysis_id: str,
) -> EmailAnalysisHistoryDetail | None:
    record = database.get(
        EmailAnalysisRecord,
        analysis_id,
    )

    if record is None:
        return None

    return record_to_history_detail(
        record
    )