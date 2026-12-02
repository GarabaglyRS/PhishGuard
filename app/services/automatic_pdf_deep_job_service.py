# from __future__ import annotations

# from dataclasses import dataclass

# from sqlalchemy import select
# from sqlalchemy.orm import Session

# from app.db.models.analysis import (
#     AnalysisJobRecord,
#     FileAnalysisRecord,
# )
# from app.services.analysis_job_service import (
#     create_analysis_job,
# )
# from app.services.automatic_messenger_analysis_job_service import (
#     SYSTEM_AUTOMATION_OWNER_SESSION_ID,
# )


# @dataclass(frozen=True)
# class AutomaticPdfDeepJobPreparation:
#     """
#     Результат подготовки автоматического
#     Deep-задания для PDF.

#     created=True означает, что вызывающий
#     код должен запустить Deep worker.

#     created=False означает, что Deep job
#     для этого Fast job уже существует.
#     """

#     job_id: str

#     created: bool

#     source_record_id: str


# def _find_existing_deep_job(
#     *,
#     database: Session,
#     parent_job_id: str,
# ) -> AnalysisJobRecord | None:
#     """
#     Ищет уже существующий Deep job
#     для конкретного automatic PDF Fast job.

#     Намеренно учитываются все статусы,
#     включая completed и failed.

#     Повторная доставка одного и того же
#     корпоративного события не должна
#     автоматически создавать второй Deep.
#     """

#     statement = (
#         select(
#             AnalysisJobRecord
#         )
#         .where(
#             AnalysisJobRecord.analysis_type
#             == "file"
#         )
#         .where(
#             AnalysisJobRecord.mode
#             == "deep"
#         )
#         .where(
#             AnalysisJobRecord.parent_job_id
#             == parent_job_id
#         )
#         .order_by(
#             AnalysisJobRecord.created_at
#         )
#         .limit(1)
#     )

#     return (
#         database.execute(
#             statement
#         )
#         .scalars()
#         .first()
#     )


# def prepare_automatic_pdf_deep_job(
#     *,
#     database: Session,
#     fast_job_id: str,
# ) -> AutomaticPdfDeepJobPreparation:
#     """
#     Создаёт отдельный automatic Deep job
#     после успешно завершённого PDF Fast.

#     Условия:

#     - source job существует;
#     - analysis_type == "file";
#     - mode == "automatic";
#     - status == "completed";
#     - существует FileAnalysisRecord;
#     - результат действительно относится к PDF.

#     Исходный PDF здесь не хранится.
#     """

#     fast_job = database.get(
#         AnalysisJobRecord,
#         fast_job_id,
#     )

#     if fast_job is None:
#         raise ValueError(
#             "Automatic PDF Fast job "
#             "не найден."
#         )

#     if (
#         fast_job.analysis_type != "file"
#         or fast_job.mode != "automatic"
#         or fast_job.status != "completed"
#         or not fast_job.result_record_id
#     ):
#         raise ValueError(
#             "Automatic Deep можно подготовить "
#             "только после завершённого "
#             "automatic PDF Fast."
#         )

#     source = database.get(
#         FileAnalysisRecord,
#         fast_job.result_record_id,
#     )

#     if (
#         source is None
#         or source.detected_type != "pdf"
#     ):
#         raise ValueError(
#             "Результат automatic PDF Fast "
#             "не найден."
#         )

#     existing = (
#         _find_existing_deep_job(
#             database=database,
#             parent_job_id=fast_job.id,
#         )
#     )

#     if existing is not None:
#         return (
#             AutomaticPdfDeepJobPreparation(
#                 job_id=existing.id,
#                 created=False,
#                 source_record_id=source.id,
#             )
#         )

#     deep_job = create_analysis_job(
#         database=database,

#         owner_session_id=(
#             SYSTEM_AUTOMATION_OWNER_SESSION_ID
#         ),

#         analysis_type="file",

#         mode="deep",

#         parent_job_id=fast_job.id,
#     )

#     return AutomaticPdfDeepJobPreparation(
#         job_id=deep_job.id,
#         created=True,
#         source_record_id=source.id,
#     )


from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models.analysis import (
    AnalysisJobRecord,
    FileAnalysisRecord,
)
from app.services.analysis_job_service import (
    create_analysis_job,
)
from app.services.automatic_messenger_analysis_job_service import (
    SYSTEM_AUTOMATION_OWNER_SESSION_ID,
)


SUPPORTED_AUTOMATIC_DEEP_TYPES = {
    "pdf",
    "docx",
    "xlsx",
}


@dataclass(
    frozen=True
)
class AutomaticFileDeepJobPreparation:

    job_id: str

    created: bool

    source_record_id: str

    detected_type: str


# Backward compatibility.
AutomaticPdfDeepJobPreparation = (
    AutomaticFileDeepJobPreparation
)


def _find_existing_deep_job(
    *,
    database: Session,
    parent_job_id: str,
) -> AnalysisJobRecord | None:
    """
    Для одного automatic Fast job
    автоматически создаётся не более
    одного Deep job.

    Учитываем также completed/failed:
    повторная доставка события
    не создаёт второй Deep.
    """

    statement = (
        select(
            AnalysisJobRecord
        )
        .where(
            AnalysisJobRecord.analysis_type
            == "file"
        )
        .where(
            AnalysisJobRecord.mode
            == "deep"
        )
        .where(
            AnalysisJobRecord.parent_job_id
            == parent_job_id
        )
        .order_by(
            AnalysisJobRecord.created_at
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


def _load_completed_automatic_source(
    *,
    database: Session,
    fast_job_id: str,
) -> tuple[
    AnalysisJobRecord,
    FileAnalysisRecord,
]:

    fast_job = database.get(
        AnalysisJobRecord,
        fast_job_id,
    )

    if fast_job is None:

        raise ValueError(
            "Automatic File Fast job "
            "не найден."
        )

    if (
        fast_job.analysis_type != "file"

        or fast_job.mode
        != "automatic"

        or fast_job.status
        != "completed"

        or not fast_job.result_record_id
    ):

        raise ValueError(
            "Automatic Deep можно "
            "подготовить только после "
            "завершённого automatic "
            "File Fast."
        )

    source = database.get(
        FileAnalysisRecord,
        fast_job.result_record_id,
    )

    if (
        source is None

        or source.detected_type
        not in SUPPORTED_AUTOMATIC_DEEP_TYPES
    ):

        raise ValueError(
            "Результат automatic File Fast "
            "не найден или формат "
            "не поддерживает Deep."
        )

    return (
        fast_job,
        source,
    )


def prepare_automatic_file_deep_job(
    *,
    database: Session,
    fast_job_id: str,
) -> AutomaticFileDeepJobPreparation:
    """
    Generic automatic Deep preparation:

        PDF
        DOCX
        XLSX
    """

    (
        fast_job,
        source,
    ) = (
        _load_completed_automatic_source(
            database=database,

            fast_job_id=(
                fast_job_id
            ),
        )
    )

    existing = (
        _find_existing_deep_job(
            database=database,

            parent_job_id=(
                fast_job.id
            ),
        )
    )

    if existing is not None:

        return (
            AutomaticFileDeepJobPreparation(
                job_id=(
                    existing.id
                ),

                created=False,

                source_record_id=(
                    source.id
                ),

                detected_type=(
                    source.detected_type
                ),
            )
        )

    deep_job = create_analysis_job(
        database=database,

        owner_session_id=(
            SYSTEM_AUTOMATION_OWNER_SESSION_ID
        ),

        analysis_type="file",

        mode="deep",

        parent_job_id=(
            fast_job.id
        ),
    )

    return (
        AutomaticFileDeepJobPreparation(
            job_id=(
                deep_job.id
            ),

            created=True,

            source_record_id=(
                source.id
            ),

            detected_type=(
                source.detected_type
            ),
        )
    )


def prepare_automatic_pdf_deep_job(
    *,
    database: Session,
    fast_job_id: str,
) -> AutomaticFileDeepJobPreparation:
    """
    Старый PDF-only API.

    Оставлен специально,
    чтобы старые PDF tests
    и automatic PDF flow
    не меняли контракт.
    """

    fast_job = database.get(
        AnalysisJobRecord,
        fast_job_id,
    )

    if fast_job is None:

        raise ValueError(
            "Automatic PDF Fast job "
            "не найден."
        )

    if (
        fast_job.analysis_type != "file"

        or fast_job.mode
        != "automatic"

        or fast_job.status
        != "completed"

        or not fast_job.result_record_id
    ):

        raise ValueError(
            "Automatic Deep можно "
            "подготовить только после "
            "завершённого "
            "automatic PDF Fast."
        )

    source = database.get(
        FileAnalysisRecord,
        fast_job.result_record_id,
    )

    if (
        source is None

        or source.detected_type
        != "pdf"
    ):

        raise ValueError(
            "Результат automatic PDF Fast "
            "не найден."
        )

    existing = (
        _find_existing_deep_job(
            database=database,

            parent_job_id=(
                fast_job.id
            ),
        )
    )

    if existing is not None:

        return (
            AutomaticFileDeepJobPreparation(
                job_id=(
                    existing.id
                ),

                created=False,

                source_record_id=(
                    source.id
                ),

                detected_type="pdf",
            )
        )

    deep_job = create_analysis_job(
        database=database,

        owner_session_id=(
            SYSTEM_AUTOMATION_OWNER_SESSION_ID
        ),

        analysis_type="file",

        mode="deep",

        parent_job_id=(
            fast_job.id
        ),
    )

    return (
        AutomaticFileDeepJobPreparation(
            job_id=(
                deep_job.id
            ),

            created=True,

            source_record_id=(
                source.id
            ),

            detected_type="pdf",
        )
    )