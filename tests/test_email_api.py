from email.message import EmailMessage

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


def make_email_bytes() -> bytes:
    message = EmailMessage()

    message[
        "Subject"
    ] = "Плановая встреча"

    message[
        "From"
    ] = "sender@example.com"

    message[
        "To"
    ] = "user@example.com"

    message.set_content(
        (
            "Здравствуйте. "
            "Встреча завтра в 11:00."
        )
    )

    return message.as_bytes()


def test_email_api_accepts_eml() -> None:
    app.dependency_overrides[
        get_db
    ] = override_get_db

    try:
        with TestClient(
            app
        ) as client:

            response = client.post(
                "/api/v1/email/analyze",
                files={
                    "file": (
                        "message.eml",
                        make_email_bytes(),
                        "message/rfc822",
                    )
                },
            )

        assert (
            response.status_code
            == 200
        )

        data = response.json()

        assert (
            data["subject"]
            == "Плановая встреча"
        )

        assert (
            data["risk_level"]
            == "low"
        )

        assert (
            data["analysis_id"]
            is not None
        )

    finally:
        app.dependency_overrides.clear()


def test_email_api_rejects_wrong_extension() -> None:
    app.dependency_overrides[
        get_db
    ] = override_get_db

    try:
        with TestClient(
            app
        ) as client:

            response = client.post(
                "/api/v1/email/analyze",
                files={
                    "file": (
                        "message.txt",
                        make_email_bytes(),
                        "text/plain",
                    )
                },
            )

        assert (
            response.status_code
            == 422
        )

    finally:
        app.dependency_overrides.clear()