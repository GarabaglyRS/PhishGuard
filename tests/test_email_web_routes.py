from __future__ import annotations

from email.message import EmailMessage
from urllib.parse import (
    parse_qs,
    urlsplit,
)
from uuid import UUID

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.db.models.analysis import (
    AnalysisJobRecord,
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
    ] = "Тестовое письмо"

    message[
        "From"
    ] = "sender@example.com"

    message[
        "To"
    ] = "user@example.com"

    message.set_content(
        "Здравствуйте."
    )

    return message.as_bytes()


def test_email_page_is_rendered() -> None:
    app.dependency_overrides[
        get_db
    ] = override_get_db

    try:
        with TestClient(
            app
        ) as client:

            response = client.get(
                "/email-analysis"
            )

        assert (
            response.status_code
            == 200
        )

        assert (
            "Проверка EML-письма"
            in response.text
        )

        assert (
            "Фишинг-анализ"
            in response.text
        )

        assert (
            "Глобальный журнал системы"
            not in response.text
        )

    finally:
        app.dependency_overrides.clear()


def test_email_form_creates_user_job(
    monkeypatch,
) -> None:
    """
    Проверяем новый ручной UX:

    - Email job создаётся;
    - тяжёлый worker в тесте не запускается;
    - пользователь остаётся
      в разделе Email;
    - job_id передаётся через query string;
    - автоматического перехода
      в /my-checks/{job_id} больше нет.
    """

    app.dependency_overrides[
        get_db
    ] = override_get_db

    def fake_email_job(
        **kwargs,
    ):
        return None

    monkeypatch.setattr(
        "app.web.email_routes."
        "run_email_analysis_job",
        fake_email_job,
    )

    try:
        with TestClient(
            app
        ) as client:

            response = client.post(
                "/analyze-email",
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

        parsed_url = urlsplit(
            str(response.url)
        )

        assert (
            parsed_url.path
            == "/email-analysis"
        )

        assert (
            "/my-checks/"
            not in parsed_url.path
        )

        query = parse_qs(
            parsed_url.query
        )

        assert (
            "job_id"
            in query
        )

        job_id = (
            query[
                "job_id"
            ][0]
        )

        assert (
            str(
                UUID(job_id)
            )
            == job_id
        )

        assert (
            "Результат проверки"
            in response.text
        )

        # Worker подменён,
        # поэтому job детерминированно
        # остаётся в очереди.
        assert (
            "Письмо поставлено в очередь"
            in response.text
        )

        assert (
            "не выполняется автоматически"
            in response.text
        )

        with Session(
            bind=test_engine
        ) as database:

            job = database.get(
                AnalysisJobRecord,
                job_id,
            )

            assert (
                job is not None
            )

            assert (
                job.analysis_type
                == "email"
            )

            assert (
                job.mode
                == "standard"
            )

            assert (
                job.status
                == "queued"
            )

    finally:
        app.dependency_overrides.clear()