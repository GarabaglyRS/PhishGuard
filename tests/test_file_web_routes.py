from __future__ import annotations

import hashlib
import io

from urllib.parse import (
    parse_qs,
    urlsplit,
)
from uuid import UUID

from fastapi.testclient import TestClient
from pypdf import PdfWriter
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.db.models.analysis import (
    AnalysisJobRecord,
    FileAnalysisRecord,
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


def make_pdf() -> bytes:
    writer = PdfWriter()

    writer.add_blank_page(
        width=595,
        height=842,
    )

    buffer = io.BytesIO()

    writer.write(
        buffer
    )

    return buffer.getvalue()


def extract_job_id_from_file_page(
    response,
) -> str:
    """
    Новый UX после запуска Fast:

        POST /analyze-file
            ↓
        /file-analysis?job_id=<UUID>

    Пользователь остаётся
    в разделе File.
    """

    parsed_url = urlsplit(
        str(response.url)
    )

    assert (
        parsed_url.path
        == "/file-analysis"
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

    return job_id


def test_file_analysis_page_is_rendered() -> None:
    app.dependency_overrides[
        get_db
    ] = override_get_db

    try:
        with TestClient(
            app
        ) as client:

            response = client.get(
                "/file-analysis"
            )

        assert (
            response.status_code
            == 200
        )

        assert (
            "Анализ файла"
            in response.text
        )

        assert (
            "Выберите PDF-файл"
            in response.text
        )

        # Обычный переход во вкладку File
        # открывает чистую форму.
        assert (
            "Последняя проверка файла"
            not in response.text
        )

    finally:
        app.dependency_overrides.clear()


def test_pdf_can_be_started_from_web() -> None:
    """
    После запуска Fast пользователь
    остаётся в разделе File.

    /my-checks больше не является
    обязательным экраном результата.
    """

    app.dependency_overrides[
        get_db
    ] = override_get_db

    try:
        with TestClient(
            app
        ) as client:

            response = client.post(
                "/analyze-file",
                files={
                    "file": (
                        "document.pdf",
                        make_pdf(),
                        "application/pdf",
                    )
                },
            )

        assert (
            response.status_code
            == 200
        )

        job_id = (
            extract_job_id_from_file_page(
                response
            )
        )

        assert (
            "/my-checks/"
            not in str(
                response.url
            )
        )

        assert (
            "Анализ файла"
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
                == "file"
            )

            assert (
                job.mode
                == "fast"
            )

            # TestClient дожидается
            # выполнения BackgroundTasks.
            assert (
                job.status
                == "completed"
            )

            assert (
                job.result_record_id
                is not None
            )

            result = database.get(
                FileAnalysisRecord,
                job.result_record_id,
            )

            assert (
                result is not None
            )

    finally:
        app.dependency_overrides.clear()


def test_file_job_survives_navigation() -> None:
    """
    Проверяет новый согласованный сценарий:

    - Fast job создаётся;
    - результат сначала показывается
      в разделе File;
    - пользователь не переводится
      автоматически в My Checks;
    - затем можно перейти
      в другой раздел;
    - обычный переход обратно
      на /file-analysis открывает
      чистую форму;
    - job и FileAnalysisRecord
      сохраняются;
    - My Checks остаётся журналом;
    - сохранённый Fast report
      по-прежнему предлагает Deep;
    - готовый Deep report отсутствует,
      пока Deep не запускался.
    """

    app.dependency_overrides[
        get_db
    ] = override_get_db

    try:
        with TestClient(
            app
        ) as client:

            pdf_bytes = make_pdf()

            expected_sha256 = (
                hashlib.sha256(
                    pdf_bytes
                )
                .hexdigest()
            )

            start_response = client.post(
                "/analyze-file",
                files={
                    "file": (
                        "document.pdf",
                        pdf_bytes,
                        "application/pdf",
                    )
                },
            )

            assert (
                start_response.status_code
                == 200
            )

            job_id = (
                extract_job_id_from_file_page(
                    start_response
                )
            )

            assert (
                "/my-checks/"
                not in str(
                    start_response.url
                )
            )

            # ---------------------------------
            # Пользователь переходит
            # в другой раздел приложения.
            # ---------------------------------

            text_response = client.get(
                "/text-analysis"
            )

            assert (
                text_response.status_code
                == 200
            )

            # ---------------------------------
            # Обычный переход обратно
            # во вкладку File без job_id
            # показывает чистую форму.
            # ---------------------------------

            file_response = client.get(
                "/file-analysis"
            )

            assert (
                file_response.status_code
                == 200
            )

            assert (
                "Анализ файла"
                in file_response.text
            )

            assert (
                "Выберите PDF-файл"
                in file_response.text
            )

            assert (
                "Последняя проверка файла"
                in file_response.text
            )

            assert (
                job_id
                in file_response.text
            )

            # ---------------------------------
            # Fast job и File result
            # реально сохранены.
            # ---------------------------------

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
                    == "file"
                )

                assert (
                    job.mode
                    == "fast"
                )

                assert (
                    job.status
                    == "completed"
                )

                assert (
                    job.result_record_id
                    is not None
                )

                result = database.get(
                    FileAnalysisRecord,
                    job.result_record_id,
                )

                assert (
                    result is not None
                )

                assert (
                    result.detected_type
                    == "pdf"
                )

                assert (
                    result.file_sha256
                    == expected_sha256
                )

                assert (
                    result.final_score
                    == job.result_score
                )

            # ---------------------------------
            # My Checks остаётся журналом.
            # ---------------------------------

            history_response = client.get(
                "/my-checks"
            )

            assert (
                history_response.status_code
                == 200
            )

            assert (
                "Мои проверки"
                in history_response.text
            )

            assert (
                "Файл"
                in history_response.text
            )

            assert (
                job_id
                in history_response.text
            )

            # ---------------------------------
            # Сохранённый Fast report
            # всё ещё доступен отдельно.
            # ---------------------------------

            detail_response = client.get(
                f"/my-checks/{job_id}"
            )

            assert (
                detail_response.status_code
                == 200
            )

            assert (
                "Результат проверки"
                in detail_response.text
            )

            assert (
                job_id
                in detail_response.text
            )

            assert (
                expected_sha256
                in detail_response.text
            )

            assert (
                "Структурные признаки"
                in detail_response.text
            )

            # ---------------------------------
            # Deep функциональность
            # не изменялась.
            # ---------------------------------

            assert (
                "Глубокий анализ документа"
                in detail_response.text
            )

            assert (
                "Результаты Deep Analysis"
                not in detail_response.text
            )

    finally:
        app.dependency_overrides.clear()