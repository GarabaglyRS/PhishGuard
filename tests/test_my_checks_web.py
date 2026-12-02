from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.db.base import Base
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
    database = Session(
        bind=test_engine
    )

    try:
        yield database

    finally:
        database.close()


def test_my_checks_page_sets_session_cookie() -> None:
    app.dependency_overrides[
        get_db
    ] = override_get_db

    try:
        with TestClient(
            app
        ) as client:

            response = client.get(
                "/my-checks"
            )

        assert (
            response.status_code
            == 200
        )

        assert (
            "Мои проверки"
            in response.text
        )

        assert (
            "phishing_analysis_session"
            in response.cookies
        )

    finally:
        app.dependency_overrides.clear()