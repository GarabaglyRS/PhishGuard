# from __future__ import annotations

# import os

# from collections.abc import Generator
# from pathlib import Path

# from dotenv import load_dotenv

# from sqlalchemy import create_engine
# from sqlalchemy.orm import (
#     Session,
#     sessionmaker,
# )

# from app.db.base import Base


# PROJECT_ROOT = (
#     Path(__file__)
#     .resolve()
#     .parents[2]
# )


# load_dotenv(
#     PROJECT_ROOT / ".env"
# )


# DATABASE_URL = os.getenv(
#     "DATABASE_URL",
#     "sqlite:///./data/phishing_analysis.db",
# ).strip()


# engine_options: dict[str, object] = {
#     "pool_pre_ping": True,
# }


# # SQLite по умолчанию запрещает использовать
# # одно соединение из разных потоков.
# #
# # FastAPI может выполнять синхронные операции
# # в разных рабочих потоках, поэтому для локальной
# # SQLite-базы отключаем эту проверку.
# if DATABASE_URL.startswith("sqlite"):
#     engine_options["connect_args"] = {
#         "check_same_thread": False,
#     }


# engine = create_engine(
#     DATABASE_URL,
#     **engine_options,
# )


# SessionLocal = sessionmaker(
#     bind=engine,
#     autoflush=False,
#     expire_on_commit=False,
# )


# def get_db() -> Generator[
#     Session,
#     None,
#     None,
# ]:
#     """
#     Создаёт одну сессию базы данных
#     на время обработки HTTP-запроса.
#     """

#     database = SessionLocal()

#     try:
#         yield database

#     finally:
#         database.close()


# def initialize_database() -> None:
#     """
#     Создаёт недостающие таблицы
#     локального прототипа.

#     Существующие таблицы и записи
#     не удаляются.

#     Позже изменения схемы будут
#     выполняться через Alembic.
#     """

#     # Регистрируем существующие модели.
#     from app.db.models.analysis import (  # noqa: F401
#         AnalysisJobRecord,
#         EmailAnalysisRecord,
#         FileAnalysisRecord,
#         TextAnalysisRecord,
#         UrlAnalysisRecord,
#     )

#     # Регистрируем новую отдельную таблицу Deep.
#     from app.db.models.deep_document_analysis import (  # noqa: F401
#         DeepDocumentAnalysisRecord,
#     )

#     Base.metadata.create_all(
#         bind=engine
#     )

from __future__ import annotations

import os

from collections.abc import Generator
from pathlib import Path

from dotenv import load_dotenv

from sqlalchemy import create_engine
from sqlalchemy.orm import (
    Session,
    sessionmaker,
)

from app.db.base import Base


PROJECT_ROOT = (
    Path(__file__)
    .resolve()
    .parents[2]
)


load_dotenv(
    PROJECT_ROOT / ".env"
)


DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "sqlite:///./data/phishing_analysis.db",
).strip()


engine_options: dict[
    str,
    object,
] = {
    "pool_pre_ping": True,
}


# SQLite по умолчанию запрещает
# использовать одно соединение
# из разных потоков.
#
# FastAPI может выполнять
# синхронные операции в разных
# рабочих потоках, поэтому
# для локального SQLite-прототипа
# отключаем эту проверку.
if DATABASE_URL.startswith(
    "sqlite"
):
    engine_options[
        "connect_args"
    ] = {
        "check_same_thread": False,
    }


engine = create_engine(
    DATABASE_URL,
    **engine_options,
)


SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    expire_on_commit=False,
)


def get_db() -> Generator[
    Session,
    None,
    None,
]:
    """
    Создаёт одну сессию базы данных
    на время обработки HTTP-запроса.
    """

    database = SessionLocal()

    try:
        yield database

    finally:
        database.close()


def initialize_database() -> None:
    """
    Создаёт недостающие таблицы
    локального прототипа.

    Существующие таблицы и записи
    не удаляются.

    create_all создаёт только
    отсутствующие таблицы.

    Изменение уже существующих
    колонок позднее должно выполняться
    через механизм миграций.
    """

    # Существующие аналитические
    # модели и пользовательские jobs.
    from app.db.models.analysis import (  # noqa: F401
        AnalysisJobRecord,
        EmailAnalysisRecord,
        FileAnalysisRecord,
        TextAnalysisRecord,
        UrlAnalysisRecord,
    )

    # Отдельная таблица результатов
    # Deep Document Analysis.
    from app.db.models.deep_document_analysis import (  # noqa: F401
        DeepDocumentAnalysisRecord,
    )

    # Автоматический корпоративный
    # поток Security Events.
    from app.db.models.security_event import (  # noqa: F401
        SecurityEventRecord,
    )

    Base.metadata.create_all(
        bind=engine
    )