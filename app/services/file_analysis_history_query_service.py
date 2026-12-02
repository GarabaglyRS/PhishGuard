from __future__ import annotations

import math

from sqlalchemy import (
    func,
    select,
)
from sqlalchemy.orm import Session

from app.db.models.analysis import (
    FileAnalysisRecord,
)
from app.schemas.file_analysis_history import (
    FileAnalysisHistoryDetail,
    FileAnalysisHistoryItem,
    FileAnalysisHistoryPage,
)


def record_to_item(
    record: FileAnalysisRecord,
) -> FileAnalysisHistoryItem:

    return FileAnalysisHistoryItem(
        id=record.id,
        created_at=record.created_at,

        detected_type=(
            record.detected_type
        ),

        size_bytes=(
            record.size_bytes
        ),

        final_score=(
            record.final_score
        ),

        risk_level=(
            record.risk_level
        ),

        structural_score=(
            record.structural_score
        ),

        text_score=(
            record.text_score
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

        analysis_limited=(
            record.analysis_limited
        ),
    )


def record_to_detail(
    record: FileAnalysisRecord,
) -> FileAnalysisHistoryDetail:

    return FileAnalysisHistoryDetail(
        id=record.id,
        created_at=record.created_at,

        file_sha256=(
            record.file_sha256
        ),

        detected_type=(
            record.detected_type
        ),

        extension=(
            record.extension
        ),

        size_bytes=(
            record.size_bytes
        ),

        extension_matches_content=(
            record.extension_matches_content
        ),

        page_count=(
            record.page_count
        ),

        extracted_text_length=(
            record.extracted_text_length
        ),

        has_extractable_text=(
            record.has_extractable_text
        ),

        analysis_limited=(
            record.analysis_limited
        ),

        has_javascript=(
            record.has_javascript
        ),

        has_open_action=(
            record.has_open_action
        ),

        has_additional_actions=(
            record.has_additional_actions
        ),

        has_launch_action=(
            record.has_launch_action
        ),

        embedded_file_count=(
            record.embedded_file_count
        ),

        structural_score=(
            record.structural_score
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

        text_nlp_phishing_probability=(
            record
            .text_nlp_phishing_probability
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

        structural_evidence=list(
            record.structural_evidence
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
    )


def list_file_analyses(
    *,
    database: Session,

    page: int = 1,

    page_size: int = 20,

    risk_level: str | None = None,

    has_urls: bool | None = None,

    analysis_limited: bool | None = None,
) -> FileAnalysisHistoryPage:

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
            FileAnalysisRecord.risk_level
            == risk_level
        )

    if has_urls is not None:
        conditions.append(
            FileAnalysisRecord.has_urls
            == has_urls
        )

    if analysis_limited is not None:
        conditions.append(
            FileAnalysisRecord.analysis_limited
            == analysis_limited
        )

    count_statement = select(
        func.count(
            FileAnalysisRecord.id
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
            FileAnalysisRecord
        )
        .order_by(
            FileAnalysisRecord
            .created_at
            .desc()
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

    return FileAnalysisHistoryPage(
        items=[
            record_to_item(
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


def get_file_analysis_by_id(
    *,
    database: Session,
    analysis_id: str,
) -> FileAnalysisHistoryDetail | None:

    record = database.get(
        FileAnalysisRecord,
        analysis_id,
    )

    if record is None:
        return None

    return record_to_detail(
        record
    )