from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models.analysis import (
    AnalysisJobRecord,
    FileAnalysisRecord,
)
from app.db.models.deep_document_analysis import (
    DeepDocumentAnalysisRecord,
)
from app.services.analysis_job_service import (
    get_owned_analysis_job,
)


SUPPORTED_DEEP_FILE_TYPES = {
    "pdf",
    "docx",
    "xlsx",
}


RESULT_FIELDS = (
    "id",
    "created_at",
    "analyzer_version",
    "model_name",
    "status",
    "decision",
    "risk_score",
    "document_phishing_probability",
    "strongest_fragment_probability",
    "phishing_threshold",
    "strong_fragment_threshold",
    "aggregation_method",
    "supporting_fragment_count",
    "strong_fragment_count",
    "uncertain_fragment_count",
    "candidate_fragment_count",
    "selected_fragment_count",
    "selection_limited",
    "analysis_limited",
    "page_count",
    "pages_with_text",
    "extracted_text_length",
    "text_truncated",
    "text_extraction_error_count",
    "fragment_results",
    "inference_seconds",
    "total_seconds",
)


def get_latest_owned_fast_job(
    *,
    database: Session,
    owner_session_id: str,
    analysis_type: str,
) -> AnalysisJobRecord | None:

    statement = (
        select(
            AnalysisJobRecord
        )
        .where(
            AnalysisJobRecord.owner_session_id
            == owner_session_id,

            AnalysisJobRecord.analysis_type
            == analysis_type,

            AnalysisJobRecord.mode
            == "fast",
        )
        .order_by(
            AnalysisJobRecord
            .created_at
            .desc()
        )
        .limit(1)
    )

    return (
        database.execute(
            statement
        )
        .scalars()
        .first()
    )


def get_owned_fast_document_source(
    *,
    database: Session,
    owner_session_id: str,
    parent_job_id: str,
) -> tuple[
    AnalysisJobRecord,
    FileAnalysisRecord,
] | None:

    parent = get_owned_analysis_job(
        database=database,

        job_id=(
            parent_job_id
        ),

        owner_session_id=(
            owner_session_id
        ),
    )

    if (
        parent is None
        or parent.analysis_type
        != "file"
        or parent.mode
        != "fast"
        or parent.status
        != "completed"
        or not parent.result_record_id
    ):
        return None

    source = database.get(
        FileAnalysisRecord,
        parent.result_record_id,
    )

    if (
        source is None
        or source.detected_type
        not in SUPPORTED_DEEP_FILE_TYPES
    ):
        return None

    return (
        parent,
        source,
    )


def get_owned_fast_pdf_source(
    *,
    database: Session,
    owner_session_id: str,
    parent_job_id: str,
):
    """
    Backward-compatible helper.
    """

    result = (
        get_owned_fast_document_source(
            database=database,

            owner_session_id=(
                owner_session_id
            ),

            parent_job_id=(
                parent_job_id
            ),
        )
    )

    if (
        result is None
        or result[1].detected_type
        != "pdf"
    ):
        return None

    return result


def record_to_safe_deep_data(
    record: DeepDocumentAnalysisRecord,
) -> dict:

    return {
        name: getattr(
            record,
            name,
        )
        for name
        in RESULT_FIELDS
    }


def get_owned_document_deep_runs(
    *,
    database: Session,
    owner_session_id: str,
    parent: AnalysisJobRecord,
    source: FileAnalysisRecord,
    focused_job_id: str | None = None,
    limit: int = 100,
) -> list[dict]:

    statement = (
        select(
            AnalysisJobRecord
        )
        .where(
            AnalysisJobRecord.owner_session_id
            == owner_session_id,

            AnalysisJobRecord.analysis_type
            == "file",

            AnalysisJobRecord.mode
            == "deep",

            AnalysisJobRecord.parent_job_id
            == parent.id,
        )
        .order_by(
            AnalysisJobRecord
            .created_at
            .desc()
        )
        .limit(
            max(
                1,
                min(
                    limit,
                    100,
                ),
            )
        )
    )

    jobs = list(
        database.execute(
            statement
        )
        .scalars()
        .all()
    )

    if (
        focused_job_id
        and all(
            job.id
            != focused_job_id
            for job
            in jobs
        )
    ):

        focused = (
            get_owned_analysis_job(
                database=database,

                job_id=(
                    focused_job_id
                ),

                owner_session_id=(
                    owner_session_id
                ),
            )
        )

        if (
            focused is not None
            and focused.analysis_type
            == "file"
            and focused.mode
            == "deep"
            and focused.parent_job_id
            == parent.id
        ):
            jobs.append(
                focused
            )

    runs: list[
        dict
    ] = []

    for job in jobs:

        result_data = None
        result_missing = False

        if job.result_record_id:

            record = database.get(
                DeepDocumentAnalysisRecord,
                job.result_record_id,
            )

            if (
                record is not None
                and record.job_id
                == job.id
                and record.parent_job_id
                == parent.id
                and record.source_analysis_type
                == "file"
                and record.source_record_id
                == source.id
                and record.file_sha256.lower()
                == source.file_sha256.lower()
            ):
                result_data = (
                    record_to_safe_deep_data(
                        record
                    )
                )

            else:
                result_missing = True

        elif (
            job.status
            == "completed"
        ):
            result_missing = True

        runs.append(
            {
                "id": job.id,

                "status": job.status,

                "progress": job.progress,

                "current_stage": (
                    job.current_stage
                ),

                "error_message": (
                    job.error_message
                ),

                "created_at": (
                    job.created_at
                ),

                "completed_at": (
                    job.completed_at
                ),

                "result_record_id": (
                    job.result_record_id
                ),

                "result": (
                    result_data
                ),

                "result_missing": (
                    result_missing
                ),

                "focused": (
                    job.id
                    == focused_job_id
                ),

                "detail_url": (
                    f"/my-checks/"
                    f"{job.id}"
                    "#deep-analysis"
                ),
            }
        )

    return runs


def get_owned_pdf_deep_runs(
    *,
    database: Session,
    owner_session_id: str,
    parent: AnalysisJobRecord,
    source: FileAnalysisRecord,
    focused_job_id: str | None = None,
    limit: int = 100,
) -> list[dict]:
    """
    Backward-compatible alias.
    """

    return get_owned_document_deep_runs(
        database=database,

        owner_session_id=(
            owner_session_id
        ),

        parent=parent,
        source=source,

        focused_job_id=(
            focused_job_id
        ),

        limit=limit,
    )
