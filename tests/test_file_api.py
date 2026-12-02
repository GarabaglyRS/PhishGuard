from __future__ import annotations

import io

from fastapi.testclient import TestClient
from pypdf import PdfWriter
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


def test_pdf_api_accepts_pdf() -> None:
    app.dependency_overrides[
        get_db
    ] = override_get_db

    try:
        with TestClient(
            app
        ) as client:

            response = client.post(
                "/api/v1/files/pdf/analyze",

                files={
                    "file": (
                        "document.pdf",
                        make_pdf(),
                        "application/pdf",
                    )
                },
            )

        assert response.status_code == 200

        data = response.json()

        assert (
            data["inspection"][
                "detected_type"
            ]
            == "pdf"
        )

        assert data["analysis_id"] is not None

    finally:
        app.dependency_overrides.clear()


def test_pdf_api_rejects_wrong_extension() -> None:
    app.dependency_overrides[
        get_db
    ] = override_get_db

    try:
        with TestClient(app) as client:
            response = client.post(
                "/api/v1/files/pdf/analyze",
                files={
                    "file": (
                        "document.txt",
                        make_pdf(),
                        "text/plain",
                    )
                },
            )

        assert response.status_code == 422

    finally:
        app.dependency_overrides.clear()


def test_pdf_api_rejects_fake_pdf() -> None:
    app.dependency_overrides[
        get_db
    ] = override_get_db

    try:
        with TestClient(app) as client:
            response = client.post(
                "/api/v1/files/pdf/analyze",
                files={
                    "file": (
                        "document.pdf",
                        b"not a real pdf",
                        "application/pdf",
                    )
                },
            )

        assert response.status_code == 422

    finally:
        app.dependency_overrides.clear()