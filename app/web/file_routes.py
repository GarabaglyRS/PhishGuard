# # from __future__ import annotations

# # from pathlib import Path
# # from typing import Annotated, Any

# # from fastapi import (
# #     APIRouter,
# #     BackgroundTasks,
# #     Depends,
# #     File,
# #     Request,
# #     UploadFile,
# # )
# # from fastapi.responses import (
# #     HTMLResponse,
# #     RedirectResponse,
# # )
# # from fastapi.templating import Jinja2Templates
# # from sqlalchemy.orm import Session

# # from app.analyzers.file.inspector import (
# #     FileInspectionError,
# #     inspect_file,
# # )
# # from app.analyzers.file.ooxml_parser import (
# #     OoxmlParsingError,
# # )
# # from app.analyzers.file.pdf_parser import (
# #     PdfParsingError,
# # )
# # from app.db.session import get_db
# # from app.services.analysis_job_service import (
# #     create_analysis_job,
# # )
# # from app.services.deep_analysis_recommendation_service import (
# #     calculate_deep_analysis_recommendation,
# # )
# # from app.services.file_analysis_job_service import (
# #     run_file_fast_job,
# # )
# # from app.services.file_upload_service import (
# #     FileUploadError,
# #     read_supported_document_upload,
# # )
# # from app.services.pdf_deep_handoff_service import (
# #     run_file_fast_job_with_handoff,
# # )
# # from app.services.user_session_service import (
# #     attach_user_session_cookie,
# #     resolve_user_session_id,
# # )


# # APP_DIR = (
# #     Path(__file__)
# #     .resolve()
# #     .parents[1]
# # )


# # templates = Jinja2Templates(
# #     directory=str(
# #         APP_DIR / "templates"
# #     )
# # )


# # router = APIRouter(
# #     tags=[
# #         "Веб-интерфейс файлов"
# #     ],
# # )


# # def build_saved_file_deep_recommendation(
# #     analysis,
# # ) -> dict | None:
# #     """
# #     Формирует Deep recommendation
# #     из уже сохранённых privacy-safe полей.

# #     Подходит для PDF / DOCX / XLSX.
# #     """

# #     if analysis is None:
# #         return None

# #     result = calculate_deep_analysis_recommendation(
# #         final_score=(
# #             analysis.final_score
# #         ),

# #         risk_level=(
# #             analysis.risk_level
# #         ),

# #         analysis_limited=(
# #             analysis.analysis_limited
# #         ),

# #         structural_score=(
# #             analysis.structural_score
# #         ),

# #         text_score=(
# #             analysis.text_score
# #         ),

# #         url_score=(
# #             analysis.url_score
# #         ),

# #         text_heuristic_score=(
# #             analysis.text_heuristic_score
# #         ),

# #         nlp_score=(
# #             analysis.text_nlp_score
# #         ),

# #         nlp_status=(
# #             analysis.text_nlp_status
# #         ),

# #         nlp_phishing_probability=(
# #             analysis
# #             .text_nlp_phishing_probability
# #         ),

# #         has_javascript=(
# #             analysis.has_javascript
# #         ),

# #         has_open_action=(
# #             analysis.has_open_action
# #         ),

# #         has_additional_actions=(
# #             analysis.has_additional_actions
# #         ),

# #         has_launch_action=(
# #             analysis.has_launch_action
# #         ),

# #         embedded_file_count=(
# #             analysis.embedded_file_count
# #         ),
# #     )

# #     return result.model_dump()


# # def build_file_page_context(
# #     *,
# #     result: dict[str, Any] | None = None,
# #     error: str | None = None,
# #     filename: str | None = None,
# #     latest_job=None,
# #     latest_analysis=None,
# #     latest_deep_analysis: dict | None = None,
# # ) -> dict[str, Any]:

# #     return {
# #         "page_title": (
# #             "Анализ файла"
# #         ),

# #         "active_page": "file",

# #         "result": result,

# #         "error": error,

# #         "filename": filename,

# #         "latest_job": (
# #             latest_job
# #         ),

# #         "latest_analysis": (
# #             latest_analysis
# #         ),

# #         "latest_deep_analysis": (
# #             latest_deep_analysis
# #         ),
# #     }


# # @router.get(
# #     "/file-analysis",
# #     response_class=HTMLResponse,
# #     summary=(
# #         "Страница анализа файлов"
# #     ),
# # )
# # def file_analysis_page(
# #     request: Request,
# #     database: Session = Depends(
# #         get_db
# #     ),
# # ) -> HTMLResponse:

# #     (
# #         owner_session_id,
# #         should_set_cookie,
# #     ) = resolve_user_session_id(
# #         request
# #     )

# #     response = (
# #         templates.TemplateResponse(
# #             request=request,

# #             name=(
# #                 "file_analysis.html"
# #             ),

# #             context=(
# #                 build_file_page_context()
# #             ),
# #         )
# #     )

# #     if should_set_cookie:

# #         attach_user_session_cookie(
# #             response=response,

# #             session_id=(
# #                 owner_session_id
# #             ),
# #         )

# #     return response


# # @router.post(
# #     "/analyze-file",
# #     summary=(
# #         "Запустить анализ документа"
# #     ),
# # )
# # async def analyze_file_form(
# #     request: Request,

# #     background_tasks: BackgroundTasks,

# #     file: Annotated[
# #         UploadFile,
# #         File(),
# #     ],

# #     database: Session = Depends(
# #         get_db
# #     ),
# # ):
# #     """
# #     Создаёт Fast job для PDF / DOCX / XLSX.

# #     PDF сохраняет прежний временный
# #     handoff для Deep.

# #     Для DOCX/XLSX на этом этапе
# #     Fast полностью работает, а generic
# #     Deep подключается следующим блоком.
# #     """

# #     filename: str | None = None

# #     try:

# #         (
# #             filename,
# #             raw_file,
# #         ) = (
# #             await
# #             read_supported_document_upload(
# #                 file
# #             )
# #         )

# #         inspection = inspect_file(
# #             raw_file=raw_file,
# #             filename=filename,
# #         )

# #         (
# #             owner_session_id,
# #             should_set_cookie,
# #         ) = resolve_user_session_id(
# #             request
# #         )

# #         job = create_analysis_job(
# #             database=database,

# #             owner_session_id=(
# #                 owner_session_id
# #             ),

# #             analysis_type="file",

# #             mode="fast",
# #         )

# #         background_tasks.add_task(
# #             run_file_fast_job_with_handoff,

# #             bind=(
# #                 database.get_bind()
# #             ),

# #             job_id=(
# #                 job.id
# #             ),

# #             raw_file=(
# #                 raw_file
# #             ),

# #             filename=(
# #                 filename
# #             ),

# #             fast_runner=(
# #                 run_file_fast_job
# #             ),
# #         )

# #         response = RedirectResponse(
# #             url=(
# #                 f"/my-checks/"
# #                 f"{job.id}"
# #             ),

# #             status_code=303,
# #         )

# #         if should_set_cookie:

# #             attach_user_session_cookie(
# #                 response=response,

# #                 session_id=(
# #                     owner_session_id
# #                 ),
# #             )

# #         return response

# #     except (
# #         FileUploadError,
# #         FileInspectionError,
# #         PdfParsingError,
# #         OoxmlParsingError,
# #         ValueError,
# #     ) as error:

# #         return (
# #             templates.TemplateResponse(
# #                 request=request,

# #                 name=(
# #                     "file_analysis.html"
# #                 ),

# #                 context=(
# #                     build_file_page_context(
# #                         filename=filename,

# #                         error=str(
# #                             error
# #                         ),
# #                     )
# #                 ),

# #                 status_code=422,
# #             )
# #         )


# from __future__ import annotations

# from pathlib import Path
# from typing import Annotated, Any

# from fastapi import (
#     APIRouter,
#     BackgroundTasks,
#     Depends,
#     File,
#     Request,
#     UploadFile,
# )
# from fastapi.responses import (
#     HTMLResponse,
#     RedirectResponse,
# )
# from fastapi.templating import (
#     Jinja2Templates,
# )
# from sqlalchemy.orm import Session

# from app.analyzers.file.inspector import (
#     FileInspectionError,
#     inspect_file,
# )
# from app.analyzers.file.ooxml_parser import (
#     OoxmlParsingError,
# )
# from app.analyzers.file.pdf_parser import (
#     PdfParsingError,
# )
# from app.db.models.analysis import (
#     FileAnalysisRecord,
# )
# from app.db.session import get_db
# from app.services.analysis_job_service import (
#     create_analysis_job,
#     get_owned_analysis_job,
# )
# from app.services.deep_analysis_recommendation_service import (
#     calculate_deep_analysis_recommendation,
# )
# from app.services.file_analysis_job_service import (
#     run_file_fast_job,
# )
# from app.services.file_upload_service import (
#     FileUploadError,
#     read_supported_document_upload,
# )
# from app.services.pdf_deep_handoff_service import (
#     run_file_fast_job_with_handoff,
# )
# from app.services.user_session_service import (
#     attach_user_session_cookie,
#     resolve_user_session_id,
# )


# APP_DIR = (
#     Path(__file__)
#     .resolve()
#     .parents[1]
# )


# templates = Jinja2Templates(
#     directory=str(
#         APP_DIR
#         / "templates"
#     )
# )


# router = APIRouter(
#     tags=[
#         "Веб-интерфейс файлов"
#     ],
# )


# def build_saved_file_deep_recommendation(
#     analysis,
# ) -> dict | None:

#     if analysis is None:
#         return None

#     result = (
#         calculate_deep_analysis_recommendation(
#             final_score=(
#                 analysis.final_score
#             ),

#             risk_level=(
#                 analysis.risk_level
#             ),

#             analysis_limited=(
#                 analysis.analysis_limited
#             ),

#             structural_score=(
#                 analysis.structural_score
#             ),

#             text_score=(
#                 analysis.text_score
#             ),

#             url_score=(
#                 analysis.url_score
#             ),

#             text_heuristic_score=(
#                 analysis.text_heuristic_score
#             ),

#             nlp_score=(
#                 analysis.text_nlp_score
#             ),

#             nlp_status=(
#                 analysis.text_nlp_status
#             ),

#             nlp_phishing_probability=(
#                 analysis
#                 .text_nlp_phishing_probability
#             ),

#             has_javascript=(
#                 analysis.has_javascript
#             ),

#             has_open_action=(
#                 analysis.has_open_action
#             ),

#             has_additional_actions=(
#                 analysis.has_additional_actions
#             ),

#             has_launch_action=(
#                 analysis.has_launch_action
#             ),

#             embedded_file_count=(
#                 analysis.embedded_file_count
#             ),
#         )
#     )

#     return result.model_dump()


# def build_file_page_context(
#     *,
#     result: dict[str, Any] | None = None,
#     error: str | None = None,
#     filename: str | None = None,
#     latest_job=None,
#     latest_analysis=None,
#     latest_deep_analysis: dict | None = None,
# ) -> dict[str, Any]:

#     return {
#         "page_title": (
#             "Анализ файла"
#         ),

#         "active_page": "file",

#         "result": result,

#         "error": error,

#         "filename": filename,

#         "latest_job": (
#             latest_job
#         ),

#         "latest_analysis": (
#             latest_analysis
#         ),

#         "latest_deep_analysis": (
#             latest_deep_analysis
#         ),
#     }


# @router.get(
#     "/file-analysis",
#     response_class=HTMLResponse,
#     summary=(
#         "Страница анализа файлов"
#     ),
# )
# def file_analysis_page(
#     request: Request,

#     job_id: str | None = None,

#     database: Session = Depends(
#         get_db
#     ),
# ) -> HTMLResponse:

#     (
#         owner_session_id,
#         should_set_cookie,
#     ) = resolve_user_session_id(
#         request
#     )

#     latest_job = None

#     latest_analysis = None

#     latest_deep_analysis = None


#     if job_id:

#         candidate = (
#             get_owned_analysis_job(
#                 database=database,

#                 job_id=job_id,

#                 owner_session_id=(
#                     owner_session_id
#                 ),
#             )
#         )

#         if (
#             candidate is not None
#             and candidate.analysis_type
#             == "file"
#             and candidate.mode
#             == "fast"
#         ):

#             latest_job = candidate


#             if (
#                 latest_job.status
#                 == "completed"
#                 and latest_job
#                 .result_record_id
#             ):

#                 latest_analysis = (
#                     database.get(
#                         FileAnalysisRecord,

#                         latest_job
#                         .result_record_id,
#                     )
#                 )


#                 if latest_analysis is not None:

#                     latest_deep_analysis = (
#                         build_saved_file_deep_recommendation(
#                             latest_analysis
#                         )
#                     )


#     response = (
#         templates.TemplateResponse(
#             request=request,

#             name=(
#                 "file_analysis.html"
#             ),

#             context=(
#                 build_file_page_context(
#                     latest_job=(
#                         latest_job
#                     ),

#                     latest_analysis=(
#                         latest_analysis
#                     ),

#                     latest_deep_analysis=(
#                         latest_deep_analysis
#                     ),
#                 )
#             ),
#         )
#     )

#     if should_set_cookie:

#         attach_user_session_cookie(
#             response=response,

#             session_id=(
#                 owner_session_id
#             ),
#         )

#     return response


# @router.post(
#     "/analyze-file",
#     summary=(
#         "Запустить анализ документа"
#     ),
# )
# async def analyze_file_form(
#     request: Request,

#     background_tasks: BackgroundTasks,

#     file: Annotated[
#         UploadFile,
#         File(),
#     ],

#     database: Session = Depends(
#         get_db
#     ),
# ):

#     filename: str | None = None

#     try:

#         (
#             filename,
#             raw_file,
#         ) = (
#             await
#             read_supported_document_upload(
#                 file
#             )
#         )

#         # Сохраняем прежнюю
#         # раннюю проверку файла.
#         inspect_file(
#             raw_file=raw_file,
#             filename=filename,
#         )

#         (
#             owner_session_id,
#             should_set_cookie,
#         ) = resolve_user_session_id(
#             request
#         )

#         job = create_analysis_job(
#             database=database,

#             owner_session_id=(
#                 owner_session_id
#             ),

#             analysis_type="file",

#             mode="fast",
#         )

#         background_tasks.add_task(
#             run_file_fast_job_with_handoff,

#             bind=(
#                 database.get_bind()
#             ),

#             job_id=(
#                 job.id
#             ),

#             raw_file=(
#                 raw_file
#             ),

#             filename=(
#                 filename
#             ),

#             fast_runner=(
#                 run_file_fast_job
#             ),
#         )

#         # -----------------------------------------
#         # Больше НЕ /my-checks/{job}.
#         #
#         # Остаёмся в разделе File.
#         # -----------------------------------------

#         response = RedirectResponse(
#             url=(
#                 "/file-analysis"
#                 f"?job_id={job.id}"
#             ),

#             status_code=303,
#         )

#         if should_set_cookie:

#             attach_user_session_cookie(
#                 response=response,

#                 session_id=(
#                     owner_session_id
#                 ),
#             )

#         return response


#     except (
#         FileUploadError,
#         FileInspectionError,
#         PdfParsingError,
#         OoxmlParsingError,
#         ValueError,
#     ) as error:

#         return (
#             templates.TemplateResponse(
#                 request=request,

#                 name=(
#                     "file_analysis.html"
#                 ),

#                 context=(
#                     build_file_page_context(
#                         filename=filename,

#                         error=str(
#                             error
#                         ),
#                     )
#                 ),

#                 status_code=422,
#             )
#         )

from __future__ import annotations

from pathlib import Path
from typing import Annotated, Any

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    Request,
    UploadFile,
)
from fastapi.responses import (
    HTMLResponse,
    RedirectResponse,
)
from fastapi.templating import (
    Jinja2Templates,
)
from sqlalchemy.orm import Session

from app.analyzers.file.inspector import (
    FileInspectionError,
    inspect_file,
)
from app.analyzers.file.ooxml_parser import (
    OoxmlParsingError,
)
from app.analyzers.file.pdf_parser import (
    PdfParsingError,
)
from app.db.models.analysis import (
    FileAnalysisRecord,
)
from app.db.session import get_db
from app.services.analysis_job_service import (
    create_analysis_job,
    get_owned_analysis_job,
    list_owned_analysis_jobs,
)
from app.services.deep_analysis_recommendation_service import (
    calculate_deep_analysis_recommendation,
)
from app.services.file_analysis_job_service import (
    run_file_fast_job,
)
from app.services.file_upload_service import (
    FileUploadError,
    read_supported_document_upload,
)
from app.services.pdf_deep_handoff_service import (
    run_file_fast_job_with_handoff,
)
from app.services.user_session_service import (
    attach_user_session_cookie,
    resolve_user_session_id,
)


APP_DIR = (
    Path(__file__)
    .resolve()
    .parents[1]
)


templates = Jinja2Templates(
    directory=str(
        APP_DIR
        / "templates"
    )
)


router = APIRouter(
    tags=[
        "Веб-интерфейс файлов"
    ],
)


def build_saved_file_deep_recommendation(
    analysis,
) -> dict | None:

    if analysis is None:
        return None

    result = (
        calculate_deep_analysis_recommendation(
            final_score=(
                analysis.final_score
            ),

            risk_level=(
                analysis.risk_level
            ),

            analysis_limited=(
                analysis.analysis_limited
            ),

            structural_score=(
                analysis.structural_score
            ),

            text_score=(
                analysis.text_score
            ),

            url_score=(
                analysis.url_score
            ),

            text_heuristic_score=(
                analysis.text_heuristic_score
            ),

            nlp_score=(
                analysis.text_nlp_score
            ),

            nlp_status=(
                analysis.text_nlp_status
            ),

            nlp_phishing_probability=(
                analysis
                .text_nlp_phishing_probability
            ),

            has_javascript=(
                analysis.has_javascript
            ),

            has_open_action=(
                analysis.has_open_action
            ),

            has_additional_actions=(
                analysis.has_additional_actions
            ),

            has_launch_action=(
                analysis.has_launch_action
            ),

            embedded_file_count=(
                analysis.embedded_file_count
            ),
        )
    )

    return result.model_dump()


def build_file_page_context(
    *,
    result: dict[str, Any] | None = None,
    error: str | None = None,
    filename: str | None = None,
    latest_job=None,
    latest_analysis=None,
    latest_deep_analysis: dict | None = None,
) -> dict[str, Any]:

    return {
        "page_title": (
            "Анализ файла"
        ),

        "active_page": "file",

        "result": result,

        "error": error,

        "filename": filename,

        "latest_job": (
            latest_job
        ),

        "latest_analysis": (
            latest_analysis
        ),

        "latest_deep_analysis": (
            latest_deep_analysis
        ),
    }


def find_latest_owned_file_fast_job(
    *,
    database: Session,
    owner_session_id: str,
):
    """
    Возвращает последнюю Fast-проверку файла
    текущего пользователя.

    Это UX-функция.

    Анализ и сохранённые результаты
    не изменяются.
    """

    jobs = (
        list_owned_analysis_jobs(
            database=database,

            owner_session_id=(
                owner_session_id
            ),
        )
    )

    candidates = [
        job
        for job in jobs
        if (
            job.analysis_type
            == "file"

            and job.mode
            == "fast"
        )
    ]

    if not candidates:
        return None

    return max(
        candidates,

        key=lambda job: (
            job.created_at
        ),
    )


@router.get(
    "/file-analysis",
    response_class=HTMLResponse,
    summary=(
        "Страница анализа файлов"
    ),
)
def file_analysis_page(
    request: Request,

    job_id: str | None = None,

    database: Session = Depends(
        get_db
    ),
) -> HTMLResponse:

    (
        owner_session_id,
        should_set_cookie,
    ) = resolve_user_session_id(
        request
    )

    latest_job = None

    latest_analysis = None

    latest_deep_analysis = None


    # -----------------------------------------
    # Если страница открыта сразу после запуска,
    # используем конкретный job_id.
    # -----------------------------------------

    if job_id:

        candidate = (
            get_owned_analysis_job(
                database=database,

                job_id=job_id,

                owner_session_id=(
                    owner_session_id
                ),
            )
        )

        if (
            candidate is not None
            and candidate.analysis_type
            == "file"
            and candidate.mode
            == "fast"
        ):

            latest_job = candidate


    # -----------------------------------------
    # Если пользователь позже снова нажал
    # вкладку «Файл», результат больше
    # визуально не исчезает.
    #
    # Показываем последнюю его Fast-проверку.
    # -----------------------------------------

    if latest_job is None:

        latest_job = (
            find_latest_owned_file_fast_job(
                database=database,

                owner_session_id=(
                    owner_session_id
                ),
            )
        )


    if (
        latest_job is not None
        and latest_job.status
        == "completed"
        and latest_job.result_record_id
    ):

        latest_analysis = (
            database.get(
                FileAnalysisRecord,

                latest_job
                .result_record_id,
            )
        )

        if latest_analysis is not None:

            latest_deep_analysis = (
                build_saved_file_deep_recommendation(
                    latest_analysis
                )
            )


    response = (
        templates.TemplateResponse(
            request=request,

            name=(
                "file_analysis.html"
            ),

            context=(
                build_file_page_context(
                    latest_job=(
                        latest_job
                    ),

                    latest_analysis=(
                        latest_analysis
                    ),

                    latest_deep_analysis=(
                        latest_deep_analysis
                    ),
                )
            ),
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


@router.post(
    "/analyze-file",
    summary=(
        "Запустить анализ документа"
    ),
)
async def analyze_file_form(
    request: Request,

    background_tasks: BackgroundTasks,

    file: Annotated[
        UploadFile,
        File(),
    ],

    database: Session = Depends(
        get_db
    ),
):

    filename: str | None = None

    try:

        (
            filename,
            raw_file,
        ) = (
            await
            read_supported_document_upload(
                file
            )
        )

        inspect_file(
            raw_file=raw_file,
            filename=filename,
        )

        (
            owner_session_id,
            should_set_cookie,
        ) = resolve_user_session_id(
            request
        )

        job = create_analysis_job(
            database=database,

            owner_session_id=(
                owner_session_id
            ),

            analysis_type="file",

            mode="fast",
        )

        background_tasks.add_task(
            run_file_fast_job_with_handoff,

            bind=(
                database.get_bind()
            ),

            job_id=(
                job.id
            ),

            raw_file=(
                raw_file
            ),

            filename=(
                filename
            ),

            fast_runner=(
                run_file_fast_job
            ),
        )

        response = RedirectResponse(
            url=(
                "/file-analysis"
                f"?job_id={job.id}"
            ),

            status_code=303,
        )

        if should_set_cookie:

            attach_user_session_cookie(
                response=response,

                session_id=(
                    owner_session_id
                ),
            )

        return response


    except (
        FileUploadError,
        FileInspectionError,
        PdfParsingError,
        OoxmlParsingError,
        ValueError,
    ) as error:

        return (
            templates.TemplateResponse(
                request=request,

                name=(
                    "file_analysis.html"
                ),

                context=(
                    build_file_page_context(
                        filename=filename,

                        error=str(
                            error
                        ),
                    )
                ),

                status_code=422,
            )
        )