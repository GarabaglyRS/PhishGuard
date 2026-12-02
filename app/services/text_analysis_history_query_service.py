from __future__ import annotations

import math

from sqlalchemy import (
    func,
    select,
)
from sqlalchemy.orm import Session

from app.db.models.analysis import (
    TextAnalysisRecord,
)
from app.schemas.text_analysis_history import (
    TextAnalysisHistoryDetail,
    TextAnalysisHistoryItem,
    TextAnalysisHistoryPage,
)


def probability_to_percent(
    probability: float | None,
) -> float | None:
    if probability is None:
        return None

    return round(
        probability * 100,
        2,
    )


def record_to_item(
    record: TextAnalysisRecord,
) -> TextAnalysisHistoryItem:
    return TextAnalysisHistoryItem(
        id=record.id,
        created_at=record.created_at,

        text_length=record.text_length,
        word_count=record.word_count,

        heuristic_score=(
            record.heuristic_score
        ),

        nlp_probability_percent=(
            probability_to_percent(
                record
                .nlp_phishing_probability
            )
        ),

        nlp_score=record.nlp_score,

        has_urls=record.has_urls,

        extracted_url_count=(
            record.extracted_url_count
        ),

        max_url_score=(
            record.max_url_score
        ),

        final_score=(
            record.final_score
        ),

        risk_level=record.risk_level,
        verdict=record.verdict,
    )


def record_to_detail(
    record: TextAnalysisRecord,
) -> TextAnalysisHistoryDetail:
    return TextAnalysisHistoryDetail(
        id=record.id,
        created_at=record.created_at,

        text_sha256=(
            record.text_sha256
        ),

        text_length=record.text_length,
        word_count=record.word_count,

        heuristic_score=(
            record.heuristic_score
        ),

        nlp_status=record.nlp_status,

        nlp_model_name=(
            record.nlp_model_name
        ),

        nlp_probability_percent=(
            probability_to_percent(
                record
                .nlp_phishing_probability
            )
        ),

        nlp_score=record.nlp_score,

        has_urls=record.has_urls,

        extracted_url_count=(
            record.extracted_url_count
        ),

        max_url_score=(
            record.max_url_score
        ),

        final_score=(
            record.final_score
        ),

        risk_level=record.risk_level,
        verdict=record.verdict,

        analyzer_version=(
            record.analyzer_version
        ),

        evidence=list(
            record.evidence or []
        ),

        nlp_categories=list(
            record.nlp_categories or []
        ),

        url_results=list(
            record.url_results or []
        ),
    )


def list_text_analyses(
    *,
    database: Session,
    page: int = 1,
    page_size: int = 20,
    risk_level: str | None = None,
    has_urls: bool | None = None,
) -> TextAnalysisHistoryPage:
    page = max(
        1,
        page,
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
            TextAnalysisRecord.risk_level
            == risk_level
        )

    if has_urls is not None:
        conditions.append(
            TextAnalysisRecord.has_urls
            == has_urls
        )

    count_statement = select(
        func.count(
            TextAnalysisRecord.id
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
            total_items / page_size
        ),
    )

    current_page = min(
        page,
        total_pages,
    )

    statement = (
        select(
            TextAnalysisRecord
        )
        .order_by(
            TextAnalysisRecord
            .created_at
            .desc(),
            TextAnalysisRecord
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

    return TextAnalysisHistoryPage(
        items=[
            record_to_item(
                record
            )
            for record in records
        ],
        page=current_page,
        page_size=page_size,
        total_items=total_items,
        total_pages=total_pages,
    )


def get_text_analysis_by_id(
    *,
    database: Session,
    analysis_id: str,
) -> TextAnalysisHistoryDetail | None:
    record = database.get(
        TextAnalysisRecord,
        analysis_id,
    )

    if record is None:
        return None

    return record_to_detail(
        record
    )