from __future__ import annotations

import hashlib

from types import SimpleNamespace

import pytest

from fastapi import FastAPI
from fastapi.testclient import TestClient

from sqlalchemy import (
    create_engine,
    func,
    select,
)
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.db.models.analysis import (
    AnalysisJobRecord,
    FileAnalysisRecord,
)
from app.db.models.deep_document_analysis import (
    DeepDocumentAnalysisRecord,
)
from app.db.session import get_db

from app.services.analysis_job_service import (
    create_analysis_job,
)
from app.api import (
    pdf_deep_analysis as api,
)


RAW_PDF = (
    b"%PDF-1.4\n"
    b"private test document\n"
    b"%%EOF"
)

OWNER = (
    "11111111-1111-4111-8111-111111111111"
)

OTHER_OWNER = (
    "22222222-2222-4222-8222-222222222222"
)


@pytest.fixture
def setup(
    monkeypatch,
):
    """
    Изолированная SQLite-база.

    Настоящая mDeBERTa не загружается,
    рабочая база проекта не используется.
    """

    engine = create_engine(
        "sqlite://",
        connect_args={
            "check_same_thread": False,
        },
        poolclass=StaticPool,
    )

    Base.metadata.create_all(
        engine
    )

    with Session(engine) as database:

        source = FileAnalysisRecord(
            file_sha256=hashlib.sha256(
                RAW_PDF
            ).hexdigest(),

            detected_type="pdf",

            extension=".pdf",

            size_bytes=len(RAW_PDF),

            extension_matches_content=True,

            final_score=67,

            risk_level="high",

            verdict="suspicious",

            analyzer_version="fast-test",
        )

        database.add(source)
        database.commit()
        database.refresh(source)

        parent = create_analysis_job(
            database=database,
            owner_session_id=OWNER,
            analysis_type="file",
            mode="fast",
        )

        parent.status = "completed"
        parent.result_record_id = source.id
        parent.result_score = 67
        parent.result_risk_level = "high"

        database.commit()

        ids = (
            parent.id,
            source.id,
        )

    app = FastAPI()

    app.include_router(
        api.router
    )

    def override_get_db():

        with Session(engine) as database:
            yield database

    app.dependency_overrides[
        get_db
    ] = override_get_db

    monkeypatch.setattr(
        api,
        "_session",
        lambda request: (
            OWNER,
            False,
        ),
    )

    monkeypatch.setattr(
        api,
        "inspect_file",
        lambda *, raw_file, filename: (
            SimpleNamespace(
                detected_type="pdf",
                extension_matches_content=True,
                sha256=hashlib.sha256(
                    raw_file
                ).hexdigest(),
            )
        ),
    )

    calls = []

    def fake_worker(
        **kwargs,
    ):
        calls.append(kwargs)
        return "completed"

    monkeypatch.setattr(
        api,
        "run_pdf_deep_job",
        fake_worker,
    )

    with TestClient(app) as client:
        yield client, engine, ids, calls

    engine.dispose()


def upload(
    client,
    parent_job_id,
    raw=RAW_PDF,
    *,
    filename="document.pdf",
    origin="http://testserver",
):
    return client.post(
        f"/api/v1/deep/pdf/{parent_job_id}",
        files={
            "file": (
                filename,
                raw,
                "application/pdf",
            )
        },
        headers={
            "Origin": origin,
        },
    )


def test_create_and_reuse(
    setup,
) -> None:

    client, engine, ids, calls = setup

    first = upload(
        client,
        ids[0],
    )

    assert first.status_code == 202

    data = first.json()

    assert data["created"] is True
    assert data["mode"] == "deep"

    assert len(calls) == 1

    assert calls[0]["raw_pdf"] == RAW_PDF

    assert (
        calls[0]["source_record_id"]
        == ids[1]
    )

    second = upload(
        client,
        ids[0],
    )

    assert second.status_code == 200

    assert second.json()["created"] is False

    assert (
        second.json()["job_id"]
        == data["job_id"]
    )

    assert len(calls) == 1

    with Session(engine) as database:

        parent = database.get(
            AnalysisJobRecord,
            ids[0],
        )

        source = database.get(
            FileAnalysisRecord,
            ids[1],
        )

        assert parent.result_score == 67
        assert source.final_score == 67


def test_wrong_file_and_owner(
    setup,
    monkeypatch,
) -> None:

    client, engine, ids, calls = setup

    response = upload(
        client,
        ids[0],
        raw=(
            b"%PDF-1.4\n"
            b"different\n"
            b"%%EOF"
        ),
    )

    assert response.status_code == 400

    monkeypatch.setattr(
        api,
        "_session",
        lambda request: (
            OTHER_OWNER,
            False,
        ),
    )

    assert upload(
        client,
        ids[0],
    ).status_code == 404

    assert client.get(
        f"/api/v1/deep/pdf/{ids[0]}"
    ).status_code == 404

    assert len(calls) == 0

    with Session(engine) as database:

        count = database.scalar(
            select(func.count())
            .select_from(
                AnalysisJobRecord
            )
        )

        assert count == 1


def test_upload_limits_and_csrf(
    setup,
    monkeypatch,
) -> None:

    client, engine, ids, calls = setup

    # Отсутствует same-origin заголовок.
    response = client.post(
        f"/api/v1/deep/pdf/{ids[0]}",
        files={
            "file": (
                "document.pdf",
                RAW_PDF,
                "application/pdf",
            )
        },
    )

    assert response.status_code == 403

    # Чужой Origin.
    response = upload(
        client,
        ids[0],
        origin="https://evil.example",
    )

    assert response.status_code == 403

    # Неподходящее расширение.
    response = upload(
        client,
        ids[0],
        filename="document.txt",
    )

    assert response.status_code == 422

    # Уменьшаем лимит только
    # внутри текущего теста.
    monkeypatch.setattr(
        api,
        "MAX_DEEP_PDF_BYTES",
        8,
    )

    response = upload(
        client,
        ids[0],
    )

    assert response.status_code == 413

    assert len(calls) == 0


def test_source_and_owned_status(
    setup,
    monkeypatch,
) -> None:

    client, engine, ids, calls = setup

    source_response = client.get(
        f"/api/v1/deep/pdf/{ids[0]}"
    )

    assert source_response.status_code == 200

    assert (
        source_response.json()
        ["source"]["fast_score"]
        == 67
    )

    response = upload(
        client,
        ids[0],
    )

    job_id = response.json()["job_id"]

    status_response = client.get(
        f"/api/v1/deep/jobs/{job_id}"
    )

    assert status_response.status_code == 200

    data = status_response.json()

    assert data["status"] == "queued"

    assert data["result"] is None

    assert (
        data["source"]["fast_risk_level"]
        == "high"
    )

    monkeypatch.setattr(
        api,
        "_session",
        lambda request: (
            OTHER_OWNER,
            False,
        ),
    )

    assert client.get(
        f"/api/v1/deep/jobs/{job_id}"
    ).status_code == 404


def test_completed_and_failed_results_remain_readable(
    setup,
) -> None:

    client, engine, ids, calls = setup

    job_id = upload(
        client,
        ids[0],
    ).json()["job_id"]

    with Session(engine) as database:

        record = DeepDocumentAnalysisRecord(
            job_id=job_id,

            parent_job_id=ids[0],

            source_analysis_type="file",

            source_record_id=ids[1],

            file_sha256=hashlib.sha256(
                RAW_PDF
            ).hexdigest(),

            source_size_bytes=len(RAW_PDF),

            analyzer_version="deep-document-1.0",

            status="available",

            decision="uncertain",

            risk_score=37,

            document_phishing_probability=0.5859,

            strongest_fragment_probability=0.6481,

            fragment_results=[
                {
                    "source": "representative",
                    "position_label": "Начало",
                    "start": 0,
                    "end": 13,
                    "phishing_probability": 0.6481,
                    "risk_score": 50,
                    "predicted_phishing": True,
                }
            ],
        )

        database.add(record)
        database.flush()

        job = database.get(
            AnalysisJobRecord,
            job_id,
        )

        job.status = "completed"

        job.result_record_id = record.id

        database.commit()

    data = client.get(
        f"/api/v1/deep/jobs/{job_id}"
    ).json()

    assert (
        data["result"]["decision"]
        == "uncertain"
    )

    assert (
        data["source"]["fast_score"]
        == 67
    )

    assert (
        "extracted_text"
        not in data["result"]
    )

    assert (
        "filename"
        not in data["result"]
    )

    # Даже если Deep NLP недоступен,
    # сохранённый диагностический результат
    # должен оставаться доступным.
    with Session(engine) as database:

        record = database.get(
            DeepDocumentAnalysisRecord,
            data["result"]["id"],
        )

        record.status = "unavailable"
        record.decision = None
        record.risk_score = None

        job = database.get(
            AnalysisJobRecord,
            job_id,
        )

        job.status = "failed"
        job.result_score = None

        database.commit()

    failed = client.get(
        f"/api/v1/deep/jobs/{job_id}"
    ).json()

    assert failed["status"] == "failed"

    assert (
        failed["result"]["status"]
        == "unavailable"
    )

    assert (
        failed["result"]["risk_score"]
        is None
    )


def test_wrong_result_link_is_rejected(
    setup,
) -> None:

    client, engine, ids, calls = setup

    job_id = upload(
        client,
        ids[0],
    ).json()["job_id"]

    with Session(engine) as database:

        job = database.get(
            AnalysisJobRecord,
            job_id,
        )

        job.result_record_id = (
            "33333333-3333-4333-8333-333333333333"
        )

        database.commit()

    assert client.get(
        f"/api/v1/deep/jobs/{job_id}"
    ).status_code == 404