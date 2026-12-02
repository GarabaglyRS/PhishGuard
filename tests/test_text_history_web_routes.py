from fastapi.testclient import (
    TestClient,
)
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.analyzers.text.analyzer import (
    analyze_text,
)
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.services.analysis_history_service import (
    save_text_analysis,
)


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


def test_text_history_page_is_rendered() -> None:
    app.dependency_overrides[
        get_db
    ] = override_get_db

    try:
        with TestClient(app) as client:
            response = client.get(
                "/history/text"
            )

        assert (
            response.status_code
            == 200
        )

        assert (
            "Текстовые сообщения"
            in response.text
        )

    finally:
        app.dependency_overrides.clear()


def test_text_analysis_detail_is_rendered() -> None:
    app.dependency_overrides[
        get_db
    ] = override_get_db

    database = Session(
        bind=test_engine
    )

    try:
        result = analyze_text(
            (
                "Срочно подтвердите "
                "учётную запись."
            )
        )

        record = save_text_analysis(
            result=result,
            database=database,
        )

        analysis_id = record.id

    finally:
        database.close()

    try:
        with TestClient(app) as client:
            response = client.get(
                f"/text-analyses/"
                f"{analysis_id}"
            )

        assert (
            response.status_code
            == 200
        )

        assert (
            analysis_id
            in response.text
        )

    finally:
        app.dependency_overrides.clear()