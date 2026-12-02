from __future__ import annotations

import hashlib

import pytest

from sqlalchemy import (
    create_engine,
    func,
    select,
)
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.db.models.analysis import (
    AnalysisJobRecord,
    FileAnalysisRecord,
)
from app.services.analysis_job_service import (
    create_analysis_job,
)
from app.services.pdf_deep_job_preparation_service import (
    DeepJobRequestError,
    prepare_pdf_deep_job,
)


RAW_PDF = (
    b"%PDF-1.4\n"
    b"illustrative test document\n"
    b"%%EOF"
)

OWNER = (
    "11111111-1111-4111-8111-111111111111"
)

OTHER_OWNER = (
    "22222222-2222-4222-8222-222222222222"
)


@pytest.fixture
def database():
    """
    Изолированная SQLite-база.

    Реальная база проекта
    не используется.
    """

    engine = create_engine(
        "sqlite://",
        connect_args={
            "check_same_thread": False,
        },
        poolclass=StaticPool,
    )

    Base.metadata.create_all(
        engine
    )

    with Session(
        engine
    ) as session:
        yield session

    engine.dispose()


def make_parent(
    database: Session,
    *,
    owner: str = OWNER,
    mode: str = "fast",
    status: str = "completed",
    analysis_type: str = "file",
    detected_type: str = "pdf",
    has_record: bool = True,
):
    """
    Создаёт тестовую Fast-запись
    и связанное задание.
    """

    source = FileAnalysisRecord(
        file_sha256=hashlib.sha256(
            RAW_PDF
        ).hexdigest(),

        detected_type=detected_type,

        extension=".pdf",

        size_bytes=len(
            RAW_PDF
        ),

        extension_matches_content=True,

        final_score=25,

        risk_level="medium",

        verdict="suspicious",

        analyzer_version="test",
    )

    database.add(
        source
    )

    database.commit()

    database.refresh(
        source
    )

    parent = create_analysis_job(
        database=database,

        owner_session_id=owner,

        analysis_type=analysis_type,

        mode=mode,
    )

    parent.status = status

    parent.result_record_id = (
        source.id
        if has_record
        else None
    )

    database.commit()

    return parent, source


def count_jobs(
    database: Session,
) -> int:
    return database.scalar(
        select(
            func.count()
        )
        .select_from(
            AnalysisJobRecord
        )
    )


def prepare(
    database: Session,
    parent: AnalysisJobRecord,
    *,
    owner: str = OWNER,
    raw: bytes = RAW_PDF,
):
    return prepare_pdf_deep_job(
        database=database,

        owner_session_id=owner,

        parent_job_id=parent.id,

        raw_pdf=raw,
    )


def test_valid_source_creates_linked_deep_job(
    database,
) -> None:

    parent, source = make_parent(
        database
    )

    prepared = prepare(
        database,
        parent,
    )

    assert prepared.created is True

    assert prepared.job.mode == "deep"

    assert (
        prepared.job.parent_job_id
        == parent.id
    )

    assert (
        prepared.job.owner_session_id
        == OWNER
    )

    assert prepared.job.status == "queued"

    assert (
        prepared.source_record_id
        == source.id
    )

    assert (
        prepared.file_sha256
        == source.file_sha256
    )

    assert parent.status == "completed"

    assert (
        prepared.job.result_record_id
        is None
    )


def test_different_file_is_rejected_before_job_creation(
    database,
) -> None:

    parent, _ = make_parent(
        database
    )

    before = count_jobs(
        database
    )

    with pytest.raises(
        DeepJobRequestError,
        match="другой файл",
    ):
        prepare(
            database,
            parent,
            raw=(
                b"%PDF-1.4\n"
                b"different\n"
                b"%%EOF"
            ),
        )

    assert count_jobs(
        database
    ) == before


def test_other_owner_cannot_access_source(
    database,
) -> None:

    parent, _ = make_parent(
        database
    )

    before = count_jobs(
        database
    )

    with pytest.raises(
        DeepJobRequestError,
        match="недоступна",
    ):
        prepare(
            database,
            parent,
            owner=OTHER_OWNER,
        )

    assert count_jobs(
        database
    ) == before


@pytest.mark.parametrize(
    "status",
    [
        "queued",
        "running",
        "failed",
    ],
)
def test_incomplete_parent_is_rejected(
    database,
    status,
) -> None:

    parent, _ = make_parent(
        database,
        status=status,
    )

    with pytest.raises(
        DeepJobRequestError,
        match="завершённой",
    ):
        prepare(
            database,
            parent,
        )


def test_deep_parent_is_rejected(
    database,
) -> None:

    parent, _ = make_parent(
        database,
        mode="deep",
    )

    with pytest.raises(
        DeepJobRequestError,
        match="Fast",
    ):
        prepare(
            database,
            parent,
        )


def test_email_parent_is_rejected_in_standalone_service(
    database,
) -> None:

    parent, _ = make_parent(
        database,
        analysis_type="email",
    )

    with pytest.raises(
        DeepJobRequestError,
        match="Fast",
    ):
        prepare(
            database,
            parent,
        )


def test_missing_source_record_is_rejected(
    database,
) -> None:

    parent, _ = make_parent(
        database,
        has_record=False,
    )

    with pytest.raises(
        DeepJobRequestError
    ):
        prepare(
            database,
            parent,
        )


def test_non_pdf_source_is_rejected(
    database,
) -> None:

    parent, _ = make_parent(
        database,
        detected_type="docx",
    )

    with pytest.raises(
        DeepJobRequestError,
        match="PDF",
    ):
        prepare(
            database,
            parent,
        )


def test_invalid_source_hash_is_rejected(
    database,
) -> None:

    parent, source = make_parent(
        database
    )

    source.file_sha256 = "invalid"

    database.commit()

    with pytest.raises(
        DeepJobRequestError,
        match="SHA-256",
    ):
        prepare(
            database,
            parent,
        )


@pytest.mark.parametrize(
    "raw",
    [
        b"",
        None,
        "not bytes",
    ],
)
def test_missing_or_invalid_bytes_are_rejected(
    database,
    raw,
) -> None:

    parent, _ = make_parent(
        database
    )

    with pytest.raises(
        DeepJobRequestError,
        match="загрузить",
    ):
        prepare(
            database,
            parent,
            raw=raw,
        )


def test_active_deep_job_is_reused(
    database,
) -> None:

    parent, _ = make_parent(
        database
    )

    first = prepare(
        database,
        parent,
    )

    before = count_jobs(
        database
    )

    second = prepare(
        database,
        parent,
    )

    assert second.created is False

    assert second.job.id == first.job.id

    assert count_jobs(
        database
    ) == before


def test_completed_deep_job_allows_new_attempt(
    database,
) -> None:

    parent, _ = make_parent(
        database
    )

    first = prepare(
        database,
        parent,
    )

    first.job.status = "completed"

    database.commit()

    second = prepare(
        database,
        parent,
    )

    assert second.created is True

    assert second.job.id != first.job.id