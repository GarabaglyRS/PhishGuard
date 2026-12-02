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

# from app.analyzers.email.eml_parser import (
#     EmlParsingError,
# )
# from app.db.session import get_db
# from app.services.analysis_job_service import (
#     create_analysis_job,
# )
# from app.services.email_analysis_job_service import (
#     run_email_analysis_job,
# )
# from app.services.email_upload_service import (
#     EmailUploadError,
#     read_eml_upload,
# )
# from app.services.user_session_service import (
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
#     tags=["Веб-интерфейс письма"],
# )


# def build_email_page_context(
#     *,
#     result: dict[
#         str,
#         Any,
#     ] | None = None,

#     error: str | None = None,

#     filename: str | None = None,
# ) -> dict[str, Any]:
#     """
#     Данные пользовательской страницы
#     Email Analyzer.
#     """

#     return {
#         "page_title": (
#             "Анализ электронной почты"
#         ),
#         "active_page": "email",
#         "result": result,
#         "error": error,
#         "filename": filename,
#     }


# @router.get(
#     "/email-analysis",
#     response_class=HTMLResponse,
#     summary="Страница анализа EML",
# )
# async def email_analysis_page(
#     request: Request,
# ) -> HTMLResponse:
#     """
#     Показывает форму загрузки EML.

#     Последняя пользовательская проверка
#     загружается через latest_check.js.
#     """

#     return templates.TemplateResponse(
#         request=request,
#         name="email_analysis.html",
#         context=(
#             build_email_page_context()
#         ),
#     )


# @router.post(
#     "/analyze-email",
#     summary="Запустить анализ EML",
# )
# async def analyze_email_form(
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
#     """
#     Создаёт пользовательский job.

#     Сам анализ EML выполняется после
#     ответа браузеру, поэтому пользователь
#     может перейти в другой раздел.
#     """

#     filename: str | None = None

#     try:
#         (
#             filename,
#             raw_eml,
#         ) = await read_eml_upload(
#             file
#         )

#         (
#             owner_session_id,
#             _should_set_cookie,
#         ) = resolve_user_session_id(
#             request
#         )

#         job = create_analysis_job(
#             database=database,
#             owner_session_id=(
#                 owner_session_id
#             ),
#             analysis_type="email",
#             mode="standard",
#         )

#         bind = database.get_bind()

#         background_tasks.add_task(
#             run_email_analysis_job,
#             bind=bind,
#             job_id=job.id,
#             raw_eml=raw_eml,
#         )

#         return RedirectResponse(
#             url=(
#                 f"/my-checks/{job.id}"
#             ),
#             status_code=303,
#         )

#     except (
#         EmailUploadError,
#         EmlParsingError,
#     ) as error:
#         return templates.TemplateResponse(
#             request=request,
#             name="email_analysis.html",
#             context=(
#                 build_email_page_context(
#                     filename=filename,
#                     error=str(error),
#                 )
#             ),
#             status_code=422,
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

from app.analyzers.email.eml_parser import (
    EmlParsingError,
)
from app.db.session import get_db
from app.services.analysis_job_service import (
    create_analysis_job,
    get_owned_analysis_job,
)
from app.services.email_analysis_job_service import (
    run_email_analysis_job,
)
from app.services.email_upload_service import (
    EmailUploadError,
    read_eml_upload,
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
    tags=["Веб-интерфейс письма"],
)


def build_email_page_context(
    *,
    result: dict[
        str,
        Any,
    ] | None = None,
    error: str | None = None,
    filename: str | None = None,
    active_job=None,
) -> dict[str, Any]:

    return {
        "page_title": (
            "Анализ электронной почты"
        ),

        "active_page": "email",

        "result": result,

        "error": error,

        "filename": filename,

        "active_job": active_job,
    }


@router.get(
    "/email-analysis",
    response_class=HTMLResponse,
    summary="Страница анализа EML",
)
async def email_analysis_page(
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

    active_job = None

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
            == "email"
            and candidate.mode
            == "standard"
        ):

            active_job = candidate

    response = (
        templates.TemplateResponse(
            request=request,

            name="email_analysis.html",

            context=(
                build_email_page_context(
                    active_job=active_job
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
    "/analyze-email",
    summary="Запустить анализ EML",
)
async def analyze_email_form(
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
            raw_eml,
        ) = await read_eml_upload(
            file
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

            analysis_type="email",

            mode="standard",
        )

        background_tasks.add_task(
            run_email_analysis_job,

            bind=(
                database.get_bind()
            ),

            job_id=job.id,

            raw_eml=raw_eml,
        )

        # -----------------------------------------
        # UX:
        #
        # раньше:
        # /analyze-email
        #     ↓
        # /my-checks/{job}
        #
        # теперь:
        # /analyze-email
        #     ↓
        # /email-analysis?job_id=...
        #
        # AnalysisJob и worker не меняются.
        # -----------------------------------------

        response = RedirectResponse(
            url=(
                "/email-analysis"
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
        EmailUploadError,
        EmlParsingError,
    ) as error:

        response = (
            templates.TemplateResponse(
                request=request,

                name="email_analysis.html",

                context=(
                    build_email_page_context(
                        filename=filename,

                        error=str(
                            error
                        ),
                    )
                ),

                status_code=422,
            )
        )

        return response