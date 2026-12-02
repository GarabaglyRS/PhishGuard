from __future__ import annotations

import hashlib
import hmac
import re

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models.analysis import (
    AnalysisJobRecord,
    FileAnalysisRecord,
)
from app.services.analysis_job_service import (
    create_analysis_job,
    get_owned_analysis_job,
)


SHA256_PATTERN = re.compile(
    r"[0-9a-fA-F]{64}\Z"
)


SUPPORTED_DEEP_FILE_TYPES = {
    "pdf",
    "docx",
    "xlsx",
}


ALLOWED_DEEP_SOURCE_MODES = {
    "fast",
    "automatic",
}


class DeepJobRequestError(
    ValueError
):
    """
    Безопасная ошибка подготовки
    Deep-задания.
    """


@dataclass(
    frozen=True
)
class PreparedFileDeepJob:
    job: AnalysisJobRecord
    created: bool
    source_record_id: str
    file_sha256: str
    detected_type: str


# Backward-compatible name.
PreparedPdfDeepJob = (
    PreparedFileDeepJob
)


def verify_owned_file_fast_source(
    *,
    database: Session,
    owner_session_id: str,
    parent_job_id: str,
    raw_file: bytes,
) -> tuple[
    AnalysisJobRecord,
    FileAnalysisRecord,
]:
    """
    Проверяет PDF/DOCX/XLSX source
    перед Deep.

    Проверяется:
    - ownership;
    - completed Fast/automatic File job;
    - FileAnalysisRecord;
    - поддерживаемый реальный тип;
    - SHA-256;
    - размер.
    """

    if (
        not isinstance(
            raw_file,
            bytes,
        )
        or not raw_file
    ):
        raise DeepJobRequestError(
            "Необходимо повторно "
            "загрузить исходный документ."
        )

    parent = get_owned_analysis_job(
        database=database,

        job_id=(
            parent_job_id
        ),

        owner_session_id=(
            owner_session_id
        ),
    )

    if parent is None:
        raise DeepJobRequestError(
            "Исходная Fast-проверка "
            "не найдена или недоступна."
        )

    if (
        parent.analysis_type
        != "file"
        or parent.mode
        not in ALLOWED_DEEP_SOURCE_MODES
        or parent.status
        != "completed"
        or not parent.result_record_id
    ):
        raise DeepJobRequestError(
            "Deep можно запустить только "
            "для завершённой Fast-проверки "
            "документа."
        )

    source = database.get(
        FileAnalysisRecord,
        parent.result_record_id,
    )

    if (
        source is None
        or source.detected_type
        not in SUPPORTED_DEEP_FILE_TYPES
    ):
        raise DeepJobRequestError(
            "Сохранённый результат "
            "поддерживаемого документа "
            "не найден."
        )

    expected_sha256 = (
        source.file_sha256
    )

    if (
        not isinstance(
            expected_sha256,
            str,
        )
        or SHA256_PATTERN.fullmatch(
            expected_sha256
        )
        is None
    ):
        raise DeepJobRequestError(
            "В исходной проверке "
            "отсутствует корректный SHA-256."
        )

    actual_sha256 = (
        hashlib.sha256(
            raw_file
        )
        .hexdigest()
    )

    if not hmac.compare_digest(
        actual_sha256,
        expected_sha256.lower(),
    ):
        raise DeepJobRequestError(
            "Выбран другой файл. Повторно "
            "загрузите тот же документ, "
            "который использовался "
            "в исходной Fast-проверке."
        )

    if (
        source.size_bytes
        != len(
            raw_file
        )
    ):
        raise DeepJobRequestError(
            "Размер выбранного документа "
            "не совпадает с исходной "
            "Fast-проверкой."
        )

    return (
        parent,
        source,
    )


def verify_owned_pdf_fast_source(
    *,
    database: Session,
    owner_session_id: str,
    parent_job_id: str,
    raw_pdf: bytes,
):
    """
    Backward-compatible PDF wrapper.
    """

    parent, source = (
        verify_owned_file_fast_source(
            database=database,

            owner_session_id=(
                owner_session_id
            ),

            parent_job_id=(
                parent_job_id
            ),

            raw_file=(
                raw_pdf
            ),
        )
    )

    if source.detected_type != "pdf":
        raise DeepJobRequestError(
            "Сохранённый результат "
            "исходного PDF не найден."
        )

    return (
        parent,
        source,
    )


def prepare_file_deep_job(
    *,
    database: Session,
    owner_session_id: str,
    parent_job_id: str,
    raw_file: bytes,
) -> PreparedFileDeepJob:
    """
    Подготавливает отдельный manual
    Deep job для PDF / DOCX / XLSX.
    """

    parent, source = (
        verify_owned_file_fast_source(
            database=database,

            owner_session_id=(
                owner_session_id
            ),

            parent_job_id=(
                parent_job_id
            ),

            raw_file=(
                raw_file
            ),
        )
    )

    if parent.mode != "fast":
        raise DeepJobRequestError(
            "Ручной Deep Analysis доступен "
            "только после пользовательской "
            "Fast-проверки документа."
        )

    active_statement = (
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

            AnalysisJobRecord.status.in_(
                (
                    "queued",
                    "running",
                )
            ),
        )
        .order_by(
            AnalysisJobRecord
            .created_at
            .desc()
        )
        .limit(1)
    )

    existing = (
        database.execute(
            active_statement
        )
        .scalars()
        .first()
    )

    if existing is not None:

        return PreparedFileDeepJob(
            job=existing,

            created=False,

            source_record_id=(
                source.id
            ),

            file_sha256=(
                source.file_sha256
            ),

            detected_type=(
                source.detected_type
            ),
        )

    job = create_analysis_job(
        database=database,

        owner_session_id=(
            owner_session_id
        ),

        analysis_type="file",

        mode="deep",

        parent_job_id=(
            parent.id
        ),
    )

    return PreparedFileDeepJob(
        job=job,

        created=True,

        source_record_id=(
            source.id
        ),

        file_sha256=(
            source.file_sha256
        ),

        detected_type=(
            source.detected_type
        ),
    )


def prepare_pdf_deep_job(
    *,
    database: Session,
    owner_session_id: str,
    parent_job_id: str,
    raw_pdf: bytes,
) -> PreparedFileDeepJob:
    """
    Backward-compatible PDF manual API.
    """

    prepared = (
        prepare_file_deep_job(
            database=database,

            owner_session_id=(
                owner_session_id
            ),

            parent_job_id=(
                parent_job_id
            ),

            raw_file=(
                raw_pdf
            ),
        )
    )

    if prepared.detected_type != "pdf":
        raise DeepJobRequestError(
            "Ручной PDF Deep доступен "
            "только для PDF."
        )

    return prepared
