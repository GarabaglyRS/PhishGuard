from __future__ import annotations

from datetime import (
    datetime,
    timedelta,
    timezone,
)
from pathlib import Path
from threading import Lock
from urllib.parse import (
    urlsplit,
)

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    HTTPException,
    Request,
    UploadFile,
)
from fastapi.encoders import (
    jsonable_encoder,
)
from fastapi.responses import (
    JSONResponse,
)
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.analyzers.file.inspector import (
    inspect_file,
)
from app.db.models.analysis import (
    AnalysisJobRecord,
    FileAnalysisRecord,
)
from app.db.models.deep_document_analysis import (
    DeepDocumentAnalysisRecord,
)
from app.db.session import get_db
from app.services.analysis_job_service import (
    get_owned_analysis_job,
)
from app.services.pdf_deep_handoff_service import (
    pdf_deep_handoff_store,
)
from app.services.pdf_deep_job_preparation_service import (
    DeepJobRequestError,
    prepare_file_deep_job,
    verify_owned_file_fast_source,
)
from app.services.pdf_deep_job_service import (
    run_file_deep_job,
    run_pdf_deep_job,
)
from app.services.user_session_service import (
    attach_user_session_cookie,
    resolve_user_session_id,
)


router = APIRouter(
    prefix="/api/v1/deep",
    tags=[
        "Deep Document"
    ],
)


MAX_DEEP_FILE_BYTES = (
    25
    * 1024
    * 1024
)


# Старый PDF regression contract
# использует именно эту константу.
MAX_DEEP_PDF_BYTES = (
    MAX_DEEP_FILE_BYTES
)


SUPPORTED_TYPES = {
    "pdf",
    "docx",
    "xlsx",
}


EXPECTED_EXTENSIONS = {
    "pdf": ".pdf",
    "docx": ".docx",
    "xlsx": ".xlsx",
}


_PREPARATION_LOCK = Lock()


def _session(
    request: Request,
) -> tuple[
    str,
    bool,
]:

    existing = getattr(
        request.state,
        "user_session_id",
        None,
    )

    if existing:

        return (
            existing,
            False,
        )

    return (
        resolve_user_session_id(
            request
        )
    )


def _response(
    data: dict,
    session_id: str,
    set_cookie: bool,
    status_code: int = 200,
) -> JSONResponse:

    response = JSONResponse(
        content=jsonable_encoder(
            data
        ),

        status_code=(
            status_code
        ),
    )

    if set_cookie:

        attach_user_session_cookie(
            response=response,

            session_id=(
                session_id
            ),
        )

    return response


def _require_same_origin(
    request: Request,
) -> None:

    supplied = (
        request.headers.get(
            "origin"
        )
        or request.headers.get(
            "referer"
        )
    )

    if not supplied:

        raise HTTPException(
            status_code=403,

            detail=(
                "Для загрузки требуется "
                "запрос с того же сайта."
            ),
        )

    try:

        candidate = urlsplit(
            supplied
        )

        expected = urlsplit(
            str(
                request.base_url
            )
        )

        valid = (
            candidate.scheme.lower()
            == expected.scheme.lower()

            and candidate.netloc.lower()
            == expected.netloc.lower()

            and candidate.scheme.lower()
            in {
                "http",
                "https",
            }

            and not candidate.username

            and not candidate.password
        )

        if request.headers.get(
            "origin"
        ):

            valid = (
                valid

                and candidate.path
                in {
                    "",
                    "/",
                }

                and not candidate.query

                and not candidate.fragment
            )

    except ValueError:

        valid = False

    if not valid:

        raise HTTPException(
            status_code=403,

            detail=(
                "Загрузка разрешена "
                "только с этого сайта."
            ),
        )


def _source(
    database: Session,
    owner: str,
    parent_job_id: str,
):
    """
    Получает принадлежащую пользователю
    завершённую Fast-проверку документа.

    Поддерживаются:

        PDF
        DOCX
        XLSX
    """

    parent = (
        get_owned_analysis_job(
            database=database,

            job_id=(
                parent_job_id
            ),

            owner_session_id=(
                owner
            ),
        )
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

        raise HTTPException(
            status_code=404,

            detail=(
                "Завершённая Fast-проверка "
                "документа не найдена."
            ),
        )

    source = database.get(
        FileAnalysisRecord,
        parent.result_record_id,
    )

    if (
        source is None

        or source.detected_type
        not in SUPPORTED_TYPES
    ):

        raise HTTPException(
            status_code=404,

            detail=(
                "Сохранённый результат "
                "документа не найден."
            ),
        )

    return (
        parent,
        source,
    )


def _read_document(
    *,
    file: UploadFile,
    expected_type: str,
) -> tuple[
    bytes,
    str,
]:
    """
    Безопасно читает документ для Deep.

    Проверяется одновременно:

    1. размер;
    2. расширение;
    3. реальный формат содержимого;
    4. соответствие extension/content.

    Поэтому, например, PDF под именем
    document.txt не принимается.
    """

    expected_extension = (
        EXPECTED_EXTENSIONS.get(
            expected_type
        )
    )

    if expected_extension is None:

        raise HTTPException(
            status_code=422,

            detail=(
                "Неподдерживаемый "
                "формат документа."
            ),
        )

    filename = (
        file.filename
        or (
            "document"
            + expected_extension
        )
    )

    actual_extension = (
        Path(
            filename
        )
        .suffix
        .lower()
    )

    # -----------------------------------------
    # ВАЖНО:
    #
    # Реальный magic/type недостаточен.
    #
    # Сохраняем прежний PDF contract:
    #
    # PDF Fast -> повторно выбирается .pdf
    #
    # И тот же принцип применяем
    # к DOCX / XLSX.
    # -----------------------------------------

    if (
        actual_extension
        != expected_extension
    ):

        raise HTTPException(
            status_code=422,

            detail=(
                "Расширение выбранного файла "
                "не соответствует формату "
                "исходной проверки. "
                f"Ожидается "
                f"{expected_extension}."
            ),
        )

    try:

        limit_bytes = (
            MAX_DEEP_PDF_BYTES

            if expected_type == "pdf"

            else MAX_DEEP_FILE_BYTES
        )

        raw_file = (
            file.file.read(
                limit_bytes
                + 1
            )
        )

    finally:

        file.file.close()

    if (
        len(
            raw_file
        )
        > limit_bytes
    ):

        raise HTTPException(
            status_code=413,

            detail=(
                "Документ превышает "
                "ограничение 25 МиБ."
            ),
        )

    if not raw_file:

        raise HTTPException(
            status_code=422,

            detail=(
                "Загруженный файл пуст."
            ),
        )

    try:

        inspection = inspect_file(
            raw_file=raw_file,

            filename=(
                filename
            ),
        )

    except ValueError:

        raise HTTPException(
            status_code=422,

            detail=(
                "Не удалось подтвердить "
                "формат документа."
            ),
        ) from None

    if (
        inspection.detected_type
        != expected_type

        or not inspection
        .extension_matches_content
    ):

        raise HTTPException(
            status_code=422,

            detail=(
                "Выбранный файл не совпадает "
                "с форматом исходной проверки."
            ),
        )

    return (
        raw_file,
        filename,
    )


def _active_deep(
    database: Session,
    owner: str,
    parent_job_id: str,
):

    statement = (
        select(
            AnalysisJobRecord
        )
        .where(
            AnalysisJobRecord.owner_session_id
            == owner,

            AnalysisJobRecord.analysis_type
            == "file",

            AnalysisJobRecord.mode
            == "deep",

            AnalysisJobRecord.parent_job_id
            == parent_job_id,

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

    return (
        database.execute(
            statement
        )
        .scalars()
        .first()
    )


def _source_data(
    parent,
    source,
    owner: str,
) -> dict:

    state, remaining = (
        pdf_deep_handoff_store.lookup(
            job_id=(
                parent.id
            ),

            owner_session_id=(
                owner
            ),

            file_sha256=(
                source.file_sha256
            ),

            size_bytes=(
                source.size_bytes
            ),

            detected_type=(
                source.detected_type
            ),
        )
    )

    expires_at = None

    if (
        state == "ready"

        and remaining
        is not None
    ):

        expires_at = (
            datetime.now(
                timezone.utc
            )

            + timedelta(
                seconds=remaining
            )
        )

    return {
        "job_id": (
            parent.id
        ),

        "record_id": (
            source.id
        ),

        "detected_type": (
            source.detected_type
        ),

        "file_sha256": (
            source.file_sha256
        ),

        "size_bytes": (
            source.size_bytes
        ),

        "page_count": (
            source.page_count
        ),

        "fast_score": (
            source.final_score
        ),

        "fast_risk_level": (
            source.risk_level
        ),

        "structural_score": (
            source.structural_score
        ),

        "url_score": (
            source.url_score
        ),

        "analysis_limited": (
            source.analysis_limited
        ),

        "has_extractable_text": (
            source.has_extractable_text
        ),

        "fast_report_url": (
            f"/my-checks/"
            f"{parent.id}"
        ),

        "instant_deep_available": (
            state
            == "ready"
        ),

        "instant_deep_pending": (
            state
            == "pending"
        ),

        "instant_deep_expires_at": (
            expires_at
        ),
    }


def _started_response(
    prepared,
    parent_job_id: str,
    owner: str,
    set_cookie: bool,
):

    return _response(
        {
            "job_id": (
                prepared.job.id
            ),

            "parent_job_id": (
                parent_job_id
            ),

            "mode": "deep",

            "detected_type": (
                prepared.detected_type
            ),

            "status": (
                prepared.job.status
            ),

            "created": (
                prepared.created
            ),

            "status_url": (
                "/api/v1/deep/jobs/"
                f"{prepared.job.id}"
            ),

            "detail_url": (
                f"/my-checks/"
                f"{prepared.job.id}"
                "#deep-analysis"
            ),
        },

        owner,
        set_cookie,

        (
            202
            if prepared.created
            else 200
        ),
    )


def _start(
    *,
    database: Session,
    background_tasks: BackgroundTasks,
    parent_job_id: str,
    owner: str,
    set_cookie: bool,
    raw_file: bytes | None,
    filename: str | None,
):

    with _PREPARATION_LOCK:

        parent, source = (
            _source(
                database,
                owner,
                parent_job_id,
            )
        )

        if raw_file is not None:

            try:

                verify_owned_file_fast_source(
                    database=database,

                    owner_session_id=(
                        owner
                    ),

                    parent_job_id=(
                        parent_job_id
                    ),

                    raw_file=(
                        raw_file
                    ),
                )

            except DeepJobRequestError as error:

                raise HTTPException(
                    status_code=400,

                    detail=str(
                        error
                    ),
                ) from None

        existing = (
            _active_deep(
                database,
                owner,
                parent_job_id,
            )
        )

        if existing is not None:

            return _response(
                {
                    "job_id": (
                        existing.id
                    ),

                    "parent_job_id": (
                        parent_job_id
                    ),

                    "mode": "deep",

                    "status": (
                        existing.status
                    ),

                    "created": False,

                    "status_url": (
                        "/api/v1/deep/jobs/"
                        f"{existing.id}"
                    ),

                    "detail_url": (
                        f"/my-checks/"
                        f"{existing.id}"
                        "#deep-analysis"
                    ),
                },

                owner,
                set_cookie,
            )

        if raw_file is None:

            raise HTTPException(
                status_code=409,

                detail=(
                    "Временная копия документа "
                    "больше недоступна. "
                    "Повторно выберите исходный файл."
                ),
            )

        try:

            prepared = (
                prepare_file_deep_job(
                    database=database,

                    owner_session_id=(
                        owner
                    ),

                    parent_job_id=(
                        parent_job_id
                    ),

                    raw_file=(
                        raw_file
                    ),
                )
            )

        except DeepJobRequestError as error:

            raise HTTPException(
                status_code=400,

                detail=str(
                    error
                ),
            ) from None

        if prepared.created:

            safe_filename = (
                filename
                or (
                    "document."
                    + source.detected_type
                )
            )

            if (
                source.detected_type
                == "pdf"
            ):

                # Старый PDF worker API
                # сохраняется полностью.
                background_tasks.add_task(
                    run_pdf_deep_job,

                    bind=(
                        database.get_bind()
                    ),

                    job_id=(
                        prepared.job.id
                    ),

                    raw_pdf=(
                        raw_file
                    ),

                    filename=(
                        safe_filename
                    ),

                    source_record_id=(
                        prepared.source_record_id
                    ),
                )

            else:

                background_tasks.add_task(
                    run_file_deep_job,

                    bind=(
                        database.get_bind()
                    ),

                    job_id=(
                        prepared.job.id
                    ),

                    raw_file=(
                        raw_file
                    ),

                    filename=(
                        safe_filename
                    ),

                    source_record_id=(
                        prepared.source_record_id
                    ),
                )

            pdf_deep_handoff_store.discard(
                parent_job_id
            )

        return _started_response(
            prepared,
            parent_job_id,
            owner,
            set_cookie,
        )


@router.get(
    "/document/{parent_job_id}"
)
@router.get(
    "/pdf/{parent_job_id}",
    include_in_schema=False,
)
def get_document_deep_source(
    parent_job_id: str,
    request: Request,
    database: Session = Depends(
        get_db
    ),
):

    owner, set_cookie = (
        _session(
            request
        )
    )

    parent, source = _source(
        database,
        owner,
        parent_job_id,
    )

    active = _active_deep(
        database,
        owner,
        parent.id,
    )

    return _response(
        {
            "source": (
                _source_data(
                    parent,
                    source,
                    owner,
                )
            ),

            "active_deep_job_id": (
                active.id

                if active is not None

                else None
            ),
        },

        owner,
        set_cookie,
    )


@router.post(
    "/document/{parent_job_id}/from-fast"
)
@router.post(
    "/pdf/{parent_job_id}/from-fast",
    include_in_schema=False,
)
def start_document_deep_from_fast(
    parent_job_id: str,
    request: Request,
    background_tasks: BackgroundTasks,
    database: Session = Depends(
        get_db
    ),
):

    _require_same_origin(
        request
    )

    owner, set_cookie = (
        _session(
            request
        )
    )

    parent, source = _source(
        database,
        owner,
        parent_job_id,
    )

    raw_file = (
        pdf_deep_handoff_store.peek(
            job_id=(
                parent.id
            ),

            owner_session_id=(
                owner
            ),

            file_sha256=(
                source.file_sha256
            ),

            size_bytes=(
                source.size_bytes
            ),

            detected_type=(
                source.detected_type
            ),
        )
    )

    return _start(
        database=database,

        background_tasks=(
            background_tasks
        ),

        parent_job_id=(
            parent.id
        ),

        owner=owner,

        set_cookie=(
            set_cookie
        ),

        raw_file=(
            raw_file
        ),

        filename=(
            "document."
            + source.detected_type
        ),
    )


@router.post(
    "/document/{parent_job_id}"
)
@router.post(
    "/pdf/{parent_job_id}",
    include_in_schema=False,
)
def start_document_deep(
    parent_job_id: str,
    request: Request,
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    database: Session = Depends(
        get_db
    ),
):

    _require_same_origin(
        request
    )

    owner, set_cookie = (
        _session(
            request
        )
    )

    parent, source = _source(
        database,
        owner,
        parent_job_id,
    )

    (
        raw_file,
        filename,
    ) = _read_document(
        file=file,

        expected_type=(
            source.detected_type
        ),
    )

    return _start(
        database=database,

        background_tasks=(
            background_tasks
        ),

        parent_job_id=(
            parent.id
        ),

        owner=owner,

        set_cookie=(
            set_cookie
        ),

        raw_file=(
            raw_file
        ),

        filename=(
            filename
        ),
    )


_RESULT_FIELDS = (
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


@router.get(
    "/jobs/{job_id}"
)
def get_document_deep_job(
    job_id: str,
    request: Request,
    database: Session = Depends(
        get_db
    ),
):

    owner, set_cookie = (
        _session(
            request
        )
    )

    job = get_owned_analysis_job(
        database=database,

        job_id=(
            job_id
        ),

        owner_session_id=(
            owner
        ),
    )

    if (
        job is None

        or job.analysis_type
        != "file"

        or job.mode
        != "deep"

        or not job.parent_job_id
    ):

        raise HTTPException(
            status_code=404,

            detail=(
                "Deep-задание не найдено."
            ),
        )

    parent, source = _source(
        database,
        owner,
        job.parent_job_id,
    )

    result = None

    if job.result_record_id:

        record = database.get(
            DeepDocumentAnalysisRecord,
            job.result_record_id,
        )

        if (
            record is None

            or record.job_id
            != job.id

            or record.parent_job_id
            != parent.id

            or record.source_analysis_type
            != "file"

            or record.source_record_id
            != source.id

            or record.file_sha256.lower()
            != source.file_sha256.lower()
        ):

            raise HTTPException(
                status_code=404,

                detail=(
                    "Deep-результат не найден."
                ),
            )

        result = {
            name: getattr(
                record,
                name,
            )

            for name
            in _RESULT_FIELDS
        }

    return _response(
        {
            "job_id": (
                job.id
            ),

            "parent_job_id": (
                parent.id
            ),

            "mode": "deep",

            "detected_type": (
                source.detected_type
            ),

            "status": (
                job.status
            ),

            "progress": (
                job.progress
            ),

            "current_stage": (
                job.current_stage
            ),

            "error_message": (
                job.error_message
            ),

            "created_at": (
                job.created_at
            ),

            "updated_at": (
                job.updated_at
            ),

            "completed_at": (
                job.completed_at
            ),

            "source": (
                _source_data(
                    parent,
                    source,
                    owner,
                )
            ),

            "result": (
                result
            ),
        },

        owner,
        set_cookie,
    )