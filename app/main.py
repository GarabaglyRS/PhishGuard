# # from __future__ import annotations

# # from contextlib import asynccontextmanager
# # from pathlib import Path

# # from fastapi import FastAPI
# # from fastapi.staticfiles import StaticFiles

# # from app.analyzers.url.ml_service import (
# #     initialize_url_ml_service,
# # )
# # from app.analyzers.text.nlp_service import (
# #     initialize_text_nlp_service,
# # )
# # from app.db.session import (
# #     initialize_database,
# # )

# # from app.api.health import (
# #     router as health_router,
# # )
# # from app.api.url_analysis import (
# #     router as url_analysis_router,
# # )
# # from app.api.analysis_history import (
# #     router as analysis_history_router,
# # )
# # from app.api.text_analysis import (
# #     router as text_analysis_router,
# # )
# # from app.api.email_analysis import (
# #     router as email_analysis_router,
# # )
# # from app.api.email_history import (
# #     router as email_history_router,
# # )
# # from app.api.file_analysis import (
# #     router as file_analysis_router,
# # )
# # from app.api.my_checks import (
# #     router as my_checks_api_router,
# # )
# # from app.api.pdf_deep_analysis import (
# #     router as pdf_deep_analysis_router,
# # )

# # from app.web.routes import (
# #     router as web_router,
# # )
# # from app.web.history_routes import (
# #     router as history_web_router,
# # )
# # from app.web.text_routes import (
# #     router as text_web_router,
# # )
# # from app.web.text_history_routes import (
# #     router as text_history_web_router,
# # )
# # from app.web.email_routes import (
# #     router as email_web_router,
# # )
# # from app.web.email_history_routes import (
# #     router as email_history_web_router,
# # )
# # from app.web.file_routes import (
# #     router as file_web_router,
# # )
# # from app.web.file_history_routes import (
# #     router as file_history_web_router,
# # )
# # from app.web.my_checks_routes import (
# #     router as my_checks_web_router,
# # )
# # from app.web.admin_routes import (
# #     router as admin_web_router,
# # )

# # from app.services.user_session_service import (
# #     attach_user_session_cookie,
# #     resolve_user_session_id,
# # )


# # APP_DIR = Path(__file__).resolve().parent


# # @asynccontextmanager
# # async def lifespan(
# #     app: FastAPI,
# # ):
# #     """
# #     Выполняет инициализацию приложения.

# #     ML-модель загружается один раз при запуске.
# #     Ошибка загрузки не останавливает веб-сервер.
# #     """

# #     initialize_database()

# #     initialize_url_ml_service()
# #     initialize_text_nlp_service()

# #     yield


# # app = FastAPI(
# #     title="Phishing Analysis System",
# #     description=(
# #         "Программный прототип модуля "
# #         "анализа фишинговых угроз."
# #     ),
# #     version="0.3.0",
# #     lifespan=lifespan,
# # )


# # @app.middleware("http")
# # async def ensure_user_session(
# #     request,
# #     call_next,
# # ):
# #     """
# #     Создаёт анонимную пользовательскую
# #     сессию для пользовательской части.

# #     Административные страницы
# #     не используют этот механизм
# #     как средство авторизации.
# #     """

# #     path = request.url.path

# #     user_surface = (
# #         path == "/"
# #         or path.startswith(
# #             "/text-analysis"
# #         )
# #         or path.startswith(
# #             "/email-analysis"
# #         )
# #         or path.startswith(
# #             "/file-analysis"
# #         )
# #         or path.startswith(
# #             "/my-checks"
# #         )
# #         or path.startswith(
# #             "/analyze"
# #         )
# #         or path.startswith(
# #             "/api/v1/my-checks"
# #         )
# #         or path.startswith(
# #             "/api/v1/deep"
# #         )
# #     )

# #     if not user_surface:
# #         return await call_next(
# #             request
# #         )

# #     (
# #         session_id,
# #         should_set_cookie,
# #     ) = resolve_user_session_id(
# #         request
# #     )

# #     request.state.user_session_id = (
# #         session_id
# #     )

# #     response = await call_next(
# #         request
# #     )

# #     if should_set_cookie:
# #         attach_user_session_cookie(
# #             response=response,
# #             session_id=session_id,
# #         )

# #     return response


# # app.mount(
# #     "/static",
# #     StaticFiles(
# #         directory=str(APP_DIR / "static")
# #     ),
# #     name="static",
# # )


# # app.include_router(
# #     health_router
# # )

# # app.include_router(
# #     url_analysis_router
# # )

# # app.include_router(
# #     web_router
# # )

# # app.include_router(
# #     analysis_history_router
# # )

# # app.include_router(
# #     history_web_router
# # )

# # app.include_router(
# #     text_analysis_router
# # )

# # app.include_router(
# #     text_web_router
# # )

# # app.include_router(
# #     text_history_web_router
# # )

# # app.include_router(
# #     email_analysis_router
# # )

# # app.include_router(
# #     email_web_router
# # )

# # app.include_router(
# #     email_history_web_router
# # )

# # app.include_router(
# #     email_history_router
# # )

# # app.include_router(
# #     file_analysis_router
# # )

# # app.include_router(
# #     file_web_router
# # )

# # app.include_router(
# #     file_history_web_router
# # )

# # app.include_router(
# #     my_checks_api_router
# # )

# # app.include_router(
# #     my_checks_web_router
# # )

# # app.include_router(
# #     admin_web_router
# # )

# # app.include_router(
# #     pdf_deep_analysis_router
# # )

# from __future__ import annotations

# from contextlib import asynccontextmanager
# from pathlib import Path

# from fastapi import FastAPI
# from fastapi.staticfiles import StaticFiles

# from app.analyzers.url.ml_service import (
#     initialize_url_ml_service,
# )
# from app.analyzers.text.nlp_service import (
#     initialize_text_nlp_service,
# )
# from app.db.session import (
#     initialize_database,
# )

# from app.api.health import (
#     router as health_router,
# )
# from app.api.url_analysis import (
#     router as url_analysis_router,
# )
# from app.api.analysis_history import (
#     router as analysis_history_router,
# )
# from app.api.text_analysis import (
#     router as text_analysis_router,
# )
# from app.api.email_analysis import (
#     router as email_analysis_router,
# )
# from app.api.email_history import (
#     router as email_history_router,
# )
# from app.api.file_analysis import (
#     router as file_analysis_router,
# )
# from app.api.my_checks import (
#     router as my_checks_api_router,
# )
# from app.api.pdf_deep_analysis import (
#     router as pdf_deep_analysis_router,
# )

# from app.intake.api import (
#     router as intake_router,
# )

# from app.web.routes import (
#     router as web_router,
# )
# from app.web.history_routes import (
#     router as history_web_router,
# )
# from app.web.text_routes import (
#     router as text_web_router,
# )
# from app.web.text_history_routes import (
#     router as text_history_web_router,
# )
# from app.web.email_routes import (
#     router as email_web_router,
# )
# from app.web.email_history_routes import (
#     router as email_history_web_router,
# )
# from app.web.file_routes import (
#     router as file_web_router,
# )
# from app.web.file_history_routes import (
#     router as file_history_web_router,
# )
# from app.web.my_checks_routes import (
#     router as my_checks_web_router,
# )
# from app.web.admin_routes import (
#     router as admin_web_router,
# )

# from app.services.user_session_service import (
#     attach_user_session_cookie,
#     resolve_user_session_id,
# )


# APP_DIR = (
#     Path(__file__)
#     .resolve()
#     .parent
# )


# @asynccontextmanager
# async def lifespan(
#     app: FastAPI,
# ):
#     """
#     Выполняет инициализацию приложения.

#     База данных и аналитические модели
#     инициализируются один раз при запуске.

#     Ошибка загрузки отдельных ML/NLP-моделей
#     не должна останавливать веб-сервер,
#     если соответствующие сервисы поддерживают
#     безопасный unavailable-режим.
#     """

#     initialize_database()

#     initialize_url_ml_service()
#     initialize_text_nlp_service()

#     yield


# app = FastAPI(
#     title="Phishing Analysis System",
#     description=(
#         "Программный прототип модуля "
#         "анализа фишинговых угроз."
#     ),
#     version="0.3.0",
#     lifespan=lifespan,
# )


# @app.middleware("http")
# async def ensure_user_session(
#     request,
#     call_next,
# ):
#     """
#     Создаёт анонимную пользовательскую
#     сессию только для ручного
#     пользовательского контура.

#     Важно:

#     /api/v1/intake/* сюда намеренно
#     не включён.

#     Intake API относится к автоматическому
#     системному контуру и предназначен
#     для взаимодействия Collection Module
#     с Analysis Module.

#     В дальнейшем для него будет применён
#     отдельный механизм service-to-service
#     аутентификации, а не пользовательская
#     cookie-сессия.
#     """

#     path = request.url.path

#     user_surface = (
#         path == "/"
#         or path.startswith(
#             "/text-analysis"
#         )
#         or path.startswith(
#             "/email-analysis"
#         )
#         or path.startswith(
#             "/file-analysis"
#         )
#         or path.startswith(
#             "/my-checks"
#         )
#         or path.startswith(
#             "/analyze"
#         )
#         or path.startswith(
#             "/api/v1/my-checks"
#         )
#         or path.startswith(
#             "/api/v1/deep"
#         )
#     )

#     if not user_surface:
#         return await call_next(
#             request
#         )

#     (
#         session_id,
#         should_set_cookie,
#     ) = resolve_user_session_id(
#         request
#     )

#     request.state.user_session_id = (
#         session_id
#     )

#     response = await call_next(
#         request
#     )

#     if should_set_cookie:
#         attach_user_session_cookie(
#             response=response,
#             session_id=session_id,
#         )

#     return response


# app.mount(
#     "/static",
#     StaticFiles(
#         directory=str(
#             APP_DIR
#             / "static"
#         )
#     ),
#     name="static",
# )


# app.include_router(
#     health_router
# )

# app.include_router(
#     url_analysis_router
# )

# app.include_router(
#     web_router
# )

# app.include_router(
#     analysis_history_router
# )

# app.include_router(
#     history_web_router
# )

# app.include_router(
#     text_analysis_router
# )

# app.include_router(
#     text_web_router
# )

# app.include_router(
#     text_history_web_router
# )

# app.include_router(
#     email_analysis_router
# )

# app.include_router(
#     email_web_router
# )

# app.include_router(
#     email_history_web_router
# )

# app.include_router(
#     email_history_router
# )

# app.include_router(
#     file_analysis_router
# )

# app.include_router(
#     file_web_router
# )

# app.include_router(
#     file_history_web_router
# )

# app.include_router(
#     my_checks_api_router
# )

# app.include_router(
#     my_checks_web_router
# )

# app.include_router(
#     admin_web_router
# )

# app.include_router(
#     pdf_deep_analysis_router
# )

# # Автоматический системный контур.
# #
# # Collection Module / collector_stub
# # будет передавать сюда NormalizedEvent.
# #
# # На этапе ARCH-2 API только принимает
# # и валидирует событие.
# app.include_router(
#     intake_router
# )

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.analyzers.url.ml_service import (
    initialize_url_ml_service,
)
from app.analyzers.text.nlp_service import (
    initialize_text_nlp_service,
)
from app.db.session import (
    initialize_database,
)

from app.api.health import (
    router as health_router,
)
from app.api.url_analysis import (
    router as url_analysis_router,
)
from app.api.analysis_history import (
    router as analysis_history_router,
)
from app.api.text_analysis import (
    router as text_analysis_router,
)
from app.api.email_analysis import (
    router as email_analysis_router,
)
from app.api.email_history import (
    router as email_history_router,
)
from app.api.file_analysis import (
    router as file_analysis_router,
)
from app.api.my_checks import (
    router as my_checks_api_router,
)
from app.api.pdf_deep_analysis import (
    router as pdf_deep_analysis_router,
)

from app.intake.api import (
    router as intake_router,
)

from app.web.routes import (
    router as web_router,
)
from app.web.history_routes import (
    router as history_web_router,
)
from app.web.text_routes import (
    router as text_web_router,
)
from app.web.text_history_routes import (
    router as text_history_web_router,
)
from app.web.email_routes import (
    router as email_web_router,
)
from app.web.email_history_routes import (
    router as email_history_web_router,
)
from app.web.file_routes import (
    router as file_web_router,
)
from app.web.file_history_routes import (
    router as file_history_web_router,
)
from app.web.my_checks_routes import (
    router as my_checks_web_router,
)
from app.web.admin_routes import (
    router as admin_web_router,
)
from app.web.security_routes import (
    router as security_web_router,
)

from app.services.user_session_service import (
    attach_user_session_cookie,
    resolve_user_session_id,
)


APP_DIR = (
    Path(__file__)
    .resolve()
    .parent
)


@asynccontextmanager
async def lifespan(
    app: FastAPI,
):
    """
    Выполняет инициализацию приложения.

    База данных и аналитические модели
    инициализируются один раз при запуске.

    Ошибка загрузки отдельных ML/NLP-моделей
    не должна останавливать веб-сервер,
    если соответствующие сервисы поддерживают
    безопасный unavailable-режим.
    """

    initialize_database()

    initialize_url_ml_service()
    initialize_text_nlp_service()

    yield


app = FastAPI(
    title="Phishing Analysis System",
    description=(
        "Программный прототип модуля "
        "анализа фишинговых угроз."
    ),
    version="0.3.0",
    lifespan=lifespan,
)


@app.middleware("http")
async def ensure_user_session(
    request,
    call_next,
):
    """
    Создаёт анонимную пользовательскую
    сессию только для ручного
    пользовательского контура.

    /api/v1/intake/* намеренно
    не использует пользовательскую
    cookie-сессию.

    /security/* также пока не относится
    к Employee session.

    После внедрения AUTH этот раздел
    будет защищён ролью security.

    Для Intake позднее будет применён
    отдельный service-to-service
    механизм аутентификации.
    """

    path = request.url.path

    user_surface = (
        path == "/"
        or path.startswith(
            "/text-analysis"
        )
        or path.startswith(
            "/email-analysis"
        )
        or path.startswith(
            "/file-analysis"
        )
        or path.startswith(
            "/my-checks"
        )
        or path.startswith(
            "/analyze"
        )
        or path.startswith(
            "/api/v1/my-checks"
        )
        or path.startswith(
            "/api/v1/deep"
        )
    )

    if not user_surface:
        return await call_next(
            request
        )

    (
        session_id,
        should_set_cookie,
    ) = resolve_user_session_id(
        request
    )

    request.state.user_session_id = (
        session_id
    )

    response = await call_next(
        request
    )

    if should_set_cookie:
        attach_user_session_cookie(
            response=response,
            session_id=session_id,
        )

    return response


app.mount(
    "/static",
    StaticFiles(
        directory=str(
            APP_DIR
            / "static"
        )
    ),
    name="static",
)


app.include_router(
    health_router
)

app.include_router(
    url_analysis_router
)

app.include_router(
    web_router
)

app.include_router(
    analysis_history_router
)

app.include_router(
    history_web_router
)

app.include_router(
    text_analysis_router
)

app.include_router(
    text_web_router
)

app.include_router(
    text_history_web_router
)

app.include_router(
    email_analysis_router
)

app.include_router(
    email_web_router
)

app.include_router(
    email_history_web_router
)

app.include_router(
    email_history_router
)

app.include_router(
    file_analysis_router
)

app.include_router(
    file_web_router
)

app.include_router(
    file_history_web_router
)

app.include_router(
    my_checks_api_router
)

app.include_router(
    my_checks_web_router
)

app.include_router(
    admin_web_router
)

app.include_router(
    security_web_router
)

app.include_router(
    pdf_deep_analysis_router
)


# Автоматический системный контур.
#
# Collection Module / collector_stub
# передаёт сюда NormalizedEvent.
#
# Intake сохраняет SecurityEvent,
# запускает автоматический Email Fast
# и выполняет Messenger Routing.
app.include_router(
    intake_router
)