# from __future__ import annotations

# from fastapi import (
#     APIRouter,
#     Depends,
#     HTTPException,
#     Request,
#     status,
# )
# from fastapi.responses import HTMLResponse
# from fastapi.templating import Jinja2Templates
# from sqlalchemy.orm import Session

# from app.db.models.analysis import (
#     EmailAnalysisRecord,
#     FileAnalysisRecord,
#     TextAnalysisRecord,
#     UrlAnalysisRecord,
# )
# from app.db.session import get_db
# from app.services.analysis_job_service import (
#     get_owned_analysis_job,
#     list_owned_analysis_jobs,
# )
# from app.services.deep_analysis_recommendation_service import (
#     calculate_deep_analysis_recommendation,
# )
# from app.services.deep_document_report_service import (
#     get_owned_document_deep_runs,
# )
# from app.services.user_session_service import (
#     attach_user_session_cookie,
#     resolve_user_session_id,
# )


# router = APIRouter(
#     tags=["Мои проверки"],
# )

# templates = Jinja2Templates(
#     directory="app/templates"
# )


# ANALYSIS_RECORD_MODELS = {
#     "url": UrlAnalysisRecord,
#     "text": TextAnalysisRecord,
#     "email": EmailAnalysisRecord,
#     "file": FileAnalysisRecord,
# }


# def record_to_template_data(record) -> dict:
#     """
#     Передаёт сохранённые privacy-safe поля.
#     Исходные тексты и файлы не восстанавливаются.
#     """

#     return {
#         column.name: getattr(
#             record,
#             column.name,
#         )
#         for column in record.__table__.columns
#     }


# def risk_level_from_score(score: int) -> str:
#     if score >= 60:
#         return "high"

#     if score >= 25:
#         return "medium"

#     return "low"


# def build_saved_file_deep_recommendation(
#     pdf_data: dict,
# ) -> dict:
#     """
#     Формирует рекомендацию исключительно
#     из уже сохранённых полей PDF.
#     """

#     final_score = int(
#         pdf_data.get(
#             "final_score",
#             pdf_data.get("score", 0),
#         )
#         or 0
#     )

#     risk_level = (
#         pdf_data.get("risk_level")
#         or risk_level_from_score(final_score)
#     )

#     result = calculate_deep_analysis_recommendation(
#         final_score=final_score,
#         risk_level=risk_level,

#         analysis_limited=bool(
#             pdf_data.get("analysis_limited", False)
#         ),

#         structural_score=int(
#             pdf_data.get("structural_score", 0) or 0
#         ),

#         text_score=int(
#             pdf_data.get("text_score", 0) or 0
#         ),

#         url_score=int(
#             pdf_data.get("url_score", 0) or 0
#         ),

#         text_heuristic_score=int(
#             pdf_data.get("text_heuristic_score", 0) or 0
#         ),

#         nlp_score=int(
#             pdf_data.get(
#                 "text_nlp_score",
#                 pdf_data.get("nlp_score", 0),
#             )
#             or 0
#         ),

#         nlp_status=(
#             pdf_data.get("text_nlp_status")
#             or pdf_data.get("nlp_status")
#         ),

#         nlp_phishing_probability=(
#             pdf_data.get(
#                 "text_nlp_phishing_probability"
#             )
#             if pdf_data.get(
#                 "text_nlp_phishing_probability"
#             ) is not None
#             else pdf_data.get(
#                 "nlp_phishing_probability"
#             )
#         ),

#         has_javascript=bool(
#             pdf_data.get("has_javascript", False)
#         ),

#         has_open_action=bool(
#             pdf_data.get("has_open_action", False)
#         ),

#         has_additional_actions=bool(
#             pdf_data.get(
#                 "has_additional_actions",
#                 False,
#             )
#         ),

#         has_launch_action=bool(
#             pdf_data.get("has_launch_action", False)
#         ),

#         embedded_file_count=int(
#             pdf_data.get("embedded_file_count", 0)
#             or 0
#         ),
#     )

#     return result.model_dump()


# def enrich_file_analysis_for_template(
#     analysis: dict,
# ) -> dict:
#     """
#     Добавляет Deep recommendation для PDF/DOCX/XLSX.
#     """

#     analysis["deep_analysis"] = (
#         build_saved_file_deep_recommendation(
#             analysis
#         )
#     )

#     return analysis


# def enrich_email_analysis_for_template(
#     analysis: dict,
# ) -> dict:
#     """
#     Добавляет рекомендации PDF-вложений.

#     Тело EML не меняется и продолжает
#     использовать обычный Text Analyzer
#     с mDeBERTa.
#     """

#     attachments = (
#         analysis.get("attachment_results")
#         or []
#     )

#     for attachment in attachments:
#         if not isinstance(attachment, dict):
#             continue

#         pdf_analysis = attachment.get(
#             "pdf_analysis"
#         )

#         if not isinstance(pdf_analysis, dict):
#             continue

#         pdf_analysis["deep_analysis"] = (
#             build_saved_file_deep_recommendation(
#                 pdf_analysis
#             )
#         )

#     return analysis


# def enrich_analysis_for_template(
#     *,
#     analysis_type: str,
#     analysis: dict,
# ) -> dict:
#     if analysis_type == "file":
#         return enrich_file_analysis_for_template(
#             analysis
#         )

#     if analysis_type == "email":
#         return enrich_email_analysis_for_template(
#             analysis
#         )

#     return analysis


# @router.get(
#     "/my-checks",
#     response_class=HTMLResponse,
# )
# def my_checks_page(
#     request: Request,
#     database: Session = Depends(get_db),
# ) -> HTMLResponse:

#     (
#         owner_session_id,
#         should_set_cookie,
#     ) = resolve_user_session_id(request)

#     jobs = list_owned_analysis_jobs(
#         database=database,
#         owner_session_id=owner_session_id,
#     )

#     response = templates.TemplateResponse(
#         request=request,
#         name="my_checks.html",
#         context={
#             "request": request,
#             "page_title": "Мои проверки",
#             "active_page": "my_checks",
#             "jobs": jobs,
#         },
#     )

#     if should_set_cookie:
#         attach_user_session_cookie(
#             response=response,
#             session_id=owner_session_id,
#         )

#     return response


# @router.get(
#     "/my-checks/{job_id}",
#     response_class=HTMLResponse,
# )
# def my_check_detail_page(
#     request: Request,
#     job_id: str,
#     database: Session = Depends(get_db),
# ) -> HTMLResponse:

#     (
#         owner_session_id,
#         should_set_cookie,
#     ) = resolve_user_session_id(request)

#     requested_job = get_owned_analysis_job(
#         database=database,
#         job_id=job_id,
#         owner_session_id=owner_session_id,
#     )

#     if requested_job is None:
#         raise HTTPException(
#             status_code=status.HTTP_404_NOT_FOUND,
#             detail="Проверка не найдена.",
#         )

#     job = requested_job
#     focused_deep_job_id = None

#     # Deep job открывает исходный Fast-отчёт.
#     # Нельзя трактовать result_record_id Deep
#     # как FileAnalysisRecord: это другая таблица.
#     if requested_job.mode == "deep":

#         if (
#             requested_job.analysis_type != "file"
#             or not requested_job.parent_job_id
#         ):
#             raise HTTPException(
#                 status_code=404,
#                 detail="Deep-проверка не найдена.",
#             )

#         parent = get_owned_analysis_job(
#             database=database,
#             job_id=requested_job.parent_job_id,
#             owner_session_id=owner_session_id,
#         )

#         if (
#             parent is None
#             or parent.analysis_type != "file"
#             or parent.mode != "fast"
#             or parent.status != "completed"
#             or not parent.result_record_id
#         ):
#             raise HTTPException(
#                 status_code=404,
#                 detail=(
#                     "Исходная Fast-проверка "
#                     "не найдена."
#                 ),
#             )

#         job = parent

#         focused_deep_job_id = requested_job.id

#     analysis = None
#     deep_runs: list[dict] = []

#     if (
#         job.status == "completed"
#         and job.result_record_id
#     ):

#         record_model = ANALYSIS_RECORD_MODELS.get(
#             job.analysis_type
#         )

#         if record_model is not None:

#             record = database.get(
#                 record_model,
#                 job.result_record_id,
#             )

#             if record is not None:

#                 analysis = record_to_template_data(
#                     record
#                 )

#                 analysis = enrich_analysis_for_template(
#                     analysis_type=job.analysis_type,
#                     analysis=analysis,
#                 )

#                 if (
#                     job.analysis_type == "file"
#                     and job.mode == "fast"
#                     and isinstance(
#                         record,
#                         FileAnalysisRecord,
#                     )
#                     and record.detected_type in {
#                         "pdf",
#                         "docx",
#                         "xlsx",
#                     }
#                 ):

#                     deep_runs = (
#                         get_owned_document_deep_runs(
#                             database=database,
#                             owner_session_id=(
#                                 owner_session_id
#                             ),
#                             parent=job,
#                             source=record,
#                             focused_job_id=(
#                                 focused_deep_job_id
#                             ),
#                         )
#                     )

#     response = templates.TemplateResponse(
#         request=request,
#         name="my_check_detail.html",
#         context={
#             "request": request,
#             "page_title": "Результат проверки",
#             "active_page": "my_checks",
#             "job": job,
#             "analysis": analysis,
#             "deep_runs": deep_runs,
#             "focused_deep_job_id": (
#                 focused_deep_job_id
#             ),
#         },
#     )

#     if should_set_cookie:
#         attach_user_session_cookie(
#             response=response,
#             session_id=owner_session_id,
#         )

#     return response

from __future__ import annotations

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Request,
    status,
)
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models.analysis import (
    AnalysisJobRecord,
    EmailAnalysisRecord,
    FileAnalysisRecord,
    TextAnalysisRecord,
    UrlAnalysisRecord,
)
from app.db.session import get_db
from app.services.analysis_job_service import (
    get_owned_analysis_job,
    list_owned_analysis_jobs,
)
from app.services.deep_analysis_recommendation_service import (
    calculate_deep_analysis_recommendation,
)
from app.services.deep_document_report_service import (
    get_owned_document_deep_runs,
)
from app.services.user_session_service import (
    attach_user_session_cookie,
    resolve_user_session_id,
)


router = APIRouter(
    tags=["Мои проверки"],
)

templates = Jinja2Templates(
    directory="app/templates"
)


ANALYSIS_RECORD_MODELS = {
    "url": UrlAnalysisRecord,
    "text": TextAnalysisRecord,
    "email": EmailAnalysisRecord,
    "file": FileAnalysisRecord,
}


SUPPORTED_DEEP_DOCUMENT_TYPES = {
    "pdf",
    "docx",
    "xlsx",
}


def record_to_template_data(
    record,
) -> dict:
    """
    Передаёт только сохранённые
    privacy-safe поля.

    Raw text / raw files здесь
    не восстанавливаются.
    """

    return {
        column.name: getattr(
            record,
            column.name,
        )
        for column
        in record.__table__.columns
    }


def risk_level_from_score(
    score: int,
) -> str:

    if score >= 60:
        return "high"

    if score >= 25:
        return "medium"

    return "low"


def build_saved_file_deep_recommendation(
    file_data: dict,
) -> dict:
    """
    Формирует Deep recommendation
    только по сохранённым File fields.

    Работает одинаково для:

        PDF
        DOCX
        XLSX
    """

    final_score = int(
        file_data.get(
            "final_score",
            file_data.get(
                "score",
                0,
            ),
        )
        or 0
    )

    risk_level = (
        file_data.get(
            "risk_level"
        )
        or risk_level_from_score(
            final_score
        )
    )

    result = (
        calculate_deep_analysis_recommendation(
            final_score=(
                final_score
            ),

            risk_level=(
                risk_level
            ),

            analysis_limited=bool(
                file_data.get(
                    "analysis_limited",
                    False,
                )
            ),

            structural_score=int(
                file_data.get(
                    "structural_score",
                    0,
                )
                or 0
            ),

            text_score=int(
                file_data.get(
                    "text_score",
                    0,
                )
                or 0
            ),

            url_score=int(
                file_data.get(
                    "url_score",
                    0,
                )
                or 0
            ),

            text_heuristic_score=int(
                file_data.get(
                    "text_heuristic_score",
                    0,
                )
                or 0
            ),

            nlp_score=int(
                file_data.get(
                    "text_nlp_score",

                    file_data.get(
                        "nlp_score",
                        0,
                    ),
                )
                or 0
            ),

            nlp_status=(
                file_data.get(
                    "text_nlp_status"
                )
                or file_data.get(
                    "nlp_status"
                )
            ),

            nlp_phishing_probability=(
                file_data.get(
                    "text_nlp_phishing_probability"
                )

                if file_data.get(
                    "text_nlp_phishing_probability"
                )
                is not None

                else file_data.get(
                    "nlp_phishing_probability"
                )
            ),

            has_javascript=bool(
                file_data.get(
                    "has_javascript",
                    False,
                )
            ),

            has_open_action=bool(
                file_data.get(
                    "has_open_action",
                    False,
                )
            ),

            has_additional_actions=bool(
                file_data.get(
                    "has_additional_actions",
                    False,
                )
            ),

            has_launch_action=bool(
                file_data.get(
                    "has_launch_action",
                    False,
                )
            ),

            embedded_file_count=int(
                file_data.get(
                    "embedded_file_count",
                    0,
                )
                or 0
            ),
        )
    )

    return result.model_dump()


def enrich_file_analysis_for_template(
    analysis: dict,
) -> dict:
    """
    Добавляет Deep recommendation
    к standalone File result.
    """

    analysis[
        "deep_analysis"
    ] = (
        build_saved_file_deep_recommendation(
            analysis
        )
    )

    return analysis


def enrich_email_analysis_for_template(
    analysis: dict,
) -> dict:
    """
    Сохраняет совместимость
    со старым Email report.

    Старый Email Analyzer мог хранить
    privacy-safe PDF result прямо
    внутри attachment_results.

    Новые полноценные child File jobs
    для PDF/DOCX/XLSX подключаются
    отдельно ниже.
    """

    attachments = (
        analysis.get(
            "attachment_results"
        )
        or []
    )

    for attachment in attachments:

        if not isinstance(
            attachment,
            dict,
        ):
            continue

        pdf_analysis = (
            attachment.get(
                "pdf_analysis"
            )
        )

        if not isinstance(
            pdf_analysis,
            dict,
        ):
            continue

        pdf_analysis[
            "deep_analysis"
        ] = (
            build_saved_file_deep_recommendation(
                pdf_analysis
            )
        )

    return analysis


def enrich_analysis_for_template(
    *,
    analysis_type: str,
    analysis: dict,
) -> dict:

    if analysis_type == "file":

        return (
            enrich_file_analysis_for_template(
                analysis
            )
        )

    if analysis_type == "email":

        return (
            enrich_email_analysis_for_template(
                analysis
            )
        )

    return analysis


def build_manual_email_document_views(
    *,
    database: Session,
    owner_session_id: str,
    email_job: AnalysisJobRecord,
) -> list[dict]:
    """
    Находит File Fast child jobs,
    созданные из вложений ручного EML.

    Структура:

        Email manual job
            ↓
        File Fast child
            ↓
        optional Deep child

    В шаблон передаются только
    privacy-safe результаты анализа.

    Raw EML, raw attachment и filename
    здесь не восстанавливаются.
    """

    statement = (
        select(
            AnalysisJobRecord
        )
        .where(
            AnalysisJobRecord
            .owner_session_id
            == owner_session_id,

            AnalysisJobRecord
            .parent_job_id
            == email_job.id,

            AnalysisJobRecord
            .analysis_type
            == "file",

            AnalysisJobRecord
            .mode
            == "fast",
        )
        .order_by(
            AnalysisJobRecord
            .created_at
        )
    )

    child_jobs = list(
        database.execute(
            statement
        )
        .scalars()
        .all()
    )

    views: list[
        dict
    ] = []

    for child_job in child_jobs:

        file_analysis = None

        deep_runs: list[
            dict
        ] = []

        detected_type = None

        file_sha256 = None

        if (
            child_job.status
            == "completed"

            and child_job
            .result_record_id
        ):

            record = database.get(
                FileAnalysisRecord,

                child_job
                .result_record_id,
            )

            if (
                record is not None

                and record.detected_type
                in SUPPORTED_DEEP_DOCUMENT_TYPES
            ):

                detected_type = (
                    record.detected_type
                )

                file_sha256 = (
                    record.file_sha256
                )

                file_analysis = (
                    record_to_template_data(
                        record
                    )
                )

                file_analysis = (
                    enrich_file_analysis_for_template(
                        file_analysis
                    )
                )

                deep_runs = (
                    get_owned_document_deep_runs(
                        database=database,

                        owner_session_id=(
                            owner_session_id
                        ),

                        parent=(
                            child_job
                        ),

                        source=(
                            record
                        ),
                    )
                )

        views.append(
            {
                "job": (
                    child_job
                ),

                "detected_type": (
                    detected_type
                ),

                "file_sha256": (
                    file_sha256
                ),

                "analysis": (
                    file_analysis
                ),

                "deep_runs": (
                    deep_runs
                ),
            }
        )

    return views


@router.get(
    "/my-checks",
    response_class=HTMLResponse,
)
def my_checks_page(
    request: Request,
    database: Session = Depends(
        get_db
    ),
) -> HTMLResponse:

    (
        owner_session_id,
        should_set_cookie,
    ) = (
        resolve_user_session_id(
            request
        )
    )

    jobs = (
        list_owned_analysis_jobs(
            database=database,

            owner_session_id=(
                owner_session_id
            ),
        )
    )

    response = (
        templates.TemplateResponse(
            request=request,

            name=(
                "my_checks.html"
            ),

            context={
                "request": (
                    request
                ),

                "page_title": (
                    "Мои проверки"
                ),

                "active_page": (
                    "my_checks"
                ),

                "jobs": (
                    jobs
                ),
            },
        )
    )

    if should_set_cookie:

        attach_user_session_cookie(
            response=response,

            session_id=(
                owner_session_id
            ),
        )

    return response


@router.get(
    "/my-checks/{job_id}",
    response_class=HTMLResponse,
)
def my_check_detail_page(
    request: Request,
    job_id: str,
    database: Session = Depends(
        get_db
    ),
) -> HTMLResponse:

    (
        owner_session_id,
        should_set_cookie,
    ) = (
        resolve_user_session_id(
            request
        )
    )

    requested_job = (
        get_owned_analysis_job(
            database=database,

            job_id=(
                job_id
            ),

            owner_session_id=(
                owner_session_id
            ),
        )
    )

    if requested_job is None:

        raise HTTPException(
            status_code=(
                status.HTTP_404_NOT_FOUND
            ),

            detail=(
                "Проверка не найдена."
            ),
        )

    job = requested_job

    focused_deep_job_id = None

    # -----------------------------------------
    # Если пользователь открыл Deep job,
    # показываем Fast source report.
    #
    # DeepDocumentAnalysisRecord находится
    # в отдельной таблице.
    # -----------------------------------------

    if (
        requested_job.mode
        == "deep"
    ):

        if (
            requested_job.analysis_type
            != "file"

            or not requested_job
            .parent_job_id
        ):

            raise HTTPException(
                status_code=404,

                detail=(
                    "Deep-проверка "
                    "не найдена."
                ),
            )

        parent = (
            get_owned_analysis_job(
                database=database,

                job_id=(
                    requested_job
                    .parent_job_id
                ),

                owner_session_id=(
                    owner_session_id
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

            or not parent
            .result_record_id
        ):

            raise HTTPException(
                status_code=404,

                detail=(
                    "Исходная Fast-проверка "
                    "не найдена."
                ),
            )

        job = (
            parent
        )

        focused_deep_job_id = (
            requested_job.id
        )

    analysis = None

    deep_runs: list[
        dict
    ] = []

    email_document_views: list[
        dict
    ] = []

    if (
        job.status
        == "completed"

        and job.result_record_id
    ):

        record_model = (
            ANALYSIS_RECORD_MODELS.get(
                job.analysis_type
            )
        )

        if record_model is not None:

            record = database.get(
                record_model,
                job.result_record_id,
            )

            if record is not None:

                analysis = (
                    record_to_template_data(
                        record
                    )
                )

                analysis = (
                    enrich_analysis_for_template(
                        analysis_type=(
                            job.analysis_type
                        ),

                        analysis=(
                            analysis
                        ),
                    )
                )

                # ---------------------------------
                # Standalone File report.
                # ---------------------------------

                if (
                    job.analysis_type
                    == "file"

                    and job.mode
                    == "fast"

                    and isinstance(
                        record,
                        FileAnalysisRecord,
                    )

                    and record.detected_type
                    in SUPPORTED_DEEP_DOCUMENT_TYPES
                ):

                    deep_runs = (
                        get_owned_document_deep_runs(
                            database=database,

                            owner_session_id=(
                                owner_session_id
                            ),

                            parent=(
                                job
                            ),

                            source=(
                                record
                            ),

                            focused_job_id=(
                                focused_deep_job_id
                            ),
                        )
                    )

                # ---------------------------------
                # Manual EML report.
                #
                # Подтягиваем его File child jobs,
                # чтобы Deep-кнопки появились
                # прямо внутри Email report.
                # ---------------------------------

                if (
                    job.analysis_type
                    == "email"

                    and isinstance(
                        record,
                        EmailAnalysisRecord,
                    )
                ):

                    email_document_views = (
                        build_manual_email_document_views(
                            database=database,

                            owner_session_id=(
                                owner_session_id
                            ),

                            email_job=(
                                job
                            ),
                        )
                    )

    response = (
        templates.TemplateResponse(
            request=request,

            name=(
                "my_check_detail.html"
            ),

            context={
                "request": (
                    request
                ),

                "page_title": (
                    "Результат проверки"
                ),

                "active_page": (
                    "my_checks"
                ),

                "job": (
                    job
                ),

                "analysis": (
                    analysis
                ),

                "deep_runs": (
                    deep_runs
                ),

                "focused_deep_job_id": (
                    focused_deep_job_id
                ),

                "email_document_views": (
                    email_document_views
                ),
            },
        )
    )

    if should_set_cookie:

        attach_user_session_cookie(
            response=response,

            session_id=(
                owner_session_id
            ),
        )

    return response