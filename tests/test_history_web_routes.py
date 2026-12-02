from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.db.models.analysis import (
    UrlAnalysisRecord,
)
from app.db.session import get_db
from app.main import app


test_engine = create_engine(
    "sqlite+pysqlite:///:memory:",
    connect_args={
        "check_same_thread": False,
    },
    poolclass=StaticPool,
)


Base.metadata.create_all(
    bind=test_engine
)


def override_get_db():
    """
    Подменяет рабочую базу
    временной базой в памяти.
    """

    database = Session(
        bind=test_engine
    )

    try:
        yield database

    finally:
        database.close()


def test_history_page_is_rendered() -> None:
    """
    Проверяет не только сервис истории,
    но и настоящий HTML-маршрут.
    """

    app.dependency_overrides[
        get_db
    ] = override_get_db

    try:
        with TestClient(app) as client:
            response = client.get(
                "/history"
            )

        assert response.status_code == 200

        assert (
            "Журнал проверок"
            in response.text
        )

    finally:
        app.dependency_overrides.clear()

def test_empty_risk_level_is_accepted() -> None:
    """
    HTML-select отправляет пустую строку
    для варианта «Все уровни».
    """

    app.dependency_overrides[
        get_db
    ] = override_get_db

    try:
        with TestClient(app) as client:
            response = client.get(
                "/history",
                params={
                    "risk_level": "",
                },
            )

        assert response.status_code == 200

    finally:
        app.dependency_overrides.clear()


def test_history_page_accepts_full_url_filter() -> None:
    app.dependency_overrides[
        get_db
    ] = override_get_db

    try:
        with TestClient(app) as client:
            response = client.get(
                "/history",
                params={
                    "domain": (
                        "https://example.com/"
                    ),
                    "risk_level": "",
                },
            )

        assert response.status_code == 200

    finally:
        app.dependency_overrides.clear()