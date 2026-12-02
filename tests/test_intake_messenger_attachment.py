from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import (
    create_engine,
    select,
)
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.db.models.analysis import (
    AnalysisJobRecord,
)
from app.db.models.security_event import (
    SecurityEventRecord,
)
from app.db.session import get_db
from app.intake.api import router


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


EVENT = {
    "schema_version": "1.0",

    "event_id": (
        "91111111-1111-4111-"
        "8111-111111111111"
    ),

    "channel": (
        "corporate_messenger"
    ),

    "source_system": (
        "messenger_demo"
    ),

    "event_type": "message",

    "occurred_at": (
        "2026-09-12T10:35:00+03:00"
    ),

    "sender": {
        "id": "employee-142",
        "is_external": False,
    },

    "recipients": [
        {
            "id": "employee-088",
        }
    ],

    "context": {
        "conversation_id": (
            "chat-known-attachment-test"
        ),

        "previous_interaction_count": 84,

        "days_since_last_interaction": 1,

        "is_group_chat": False,
    },

    "payload": {
        "format": "text",

        "text": (
            "Привет, посмотри, пожалуйста, "
            "документ во вложении."
        ),
    },

    "artifacts": [
        {
            "artifact_id": (
                "92222222-2222-4222-"
                "8222-222222222222"
            ),

            "type": "pdf",

            "ref": (
                "collector://messenger/"
                "known_colleague_attachment.pdf"
            ),

            "filename": (
                "known_colleague_attachment.pdf"
            ),

            "content_type": (
                "application/pdf"
            ),

            "sha256": (
                "a" * 64
            ),

            "size_bytes": 123,
        }
    ],
}


def override_get_db():

    database = Session(
        bind=test_engine
    )

    try:
        yield database

    finally:
        database.close()


def create_client() -> TestClient:

    app = FastAPI()

    app.include_router(
        router
    )

    app.dependency_overrides[
        get_db
    ] = override_get_db

    return TestClient(
        app
    )


def clear_database() -> None:

    with Session(
        bind=test_engine
    ) as database:

        database.query(
            SecurityEventRecord
        ).delete()

        database.query(
            AnalysisJobRecord
        ).delete()

        database.commit()


def test_messenger_attachment_creates_text_and_child_file_jobs(
    monkeypatch,
) -> None:

    clear_database()

    text_calls: list[dict] = []
    pdf_calls: list[dict] = []

    monkeypatch.setattr(
        (
            "app.intake.api."
            "run_automatic_messenger_analysis_job"
        ),
        lambda **kwargs: (
            text_calls.append(
                kwargs
            )
        ),
    )

    monkeypatch.setattr(
        (
            "app.intake.api."
            "run_automatic_messenger_pdf_job"
        ),
        lambda **kwargs: (
            pdf_calls.append(
                kwargs
            )
        ),
    )

    with create_client() as client:

        response = client.post(
            "/api/v1/intake/events",
            json=EVENT,
        )

    assert (
        response.status_code
        == 202
    )

    assert (
        len(text_calls)
        == 1
    )

    assert (
        len(pdf_calls)
        == 1
    )

    with Session(
        bind=test_engine
    ) as database:

        event = (
            database.execute(
                select(
                    SecurityEventRecord
                )
                .where(
                    SecurityEventRecord
                    .event_id
                    == EVENT[
                        "event_id"
                    ]
                )
            )
            .scalars()
            .one()
        )

        assert (
            event.routing_risk_score
            == 30
        )

        assert (
            event.routing_status
            == "analysis_required"
        )

        assert (
            event.artifact_count
            == 1
        )

        assert (
            event.primary_analysis_job_id
            is not None
        )

        primary_job = database.get(
            AnalysisJobRecord,
            event.primary_analysis_job_id,
        )

        assert primary_job is not None

        assert (
            primary_job.analysis_type
            == "text"
        )

        assert (
            primary_job.mode
            == "automatic"
        )

        child_job = (
            database.execute(
                select(
                    AnalysisJobRecord
                )
                .where(
                    AnalysisJobRecord.parent_job_id
                    == primary_job.id
                )
                .where(
                    AnalysisJobRecord.analysis_type
                    == "file"
                )
                .where(
                    AnalysisJobRecord.mode
                    == "automatic"
                )
            )
            .scalars()
            .one()
        )

        assert (
            child_job.parent_job_id
            == primary_job.id
        )


def test_repeated_event_does_not_create_second_file_job(
    monkeypatch,
) -> None:

    clear_database()

    text_calls: list[dict] = []
    pdf_calls: list[dict] = []

    monkeypatch.setattr(
        (
            "app.intake.api."
            "run_automatic_messenger_analysis_job"
        ),
        lambda **kwargs: (
            text_calls.append(
                kwargs
            )
        ),
    )

    monkeypatch.setattr(
        (
            "app.intake.api."
            "run_automatic_messenger_pdf_job"
        ),
        lambda **kwargs: (
            pdf_calls.append(
                kwargs
            )
        ),
    )

    with create_client() as client:

        first = client.post(
            "/api/v1/intake/events",
            json=EVENT,
        )

        second = client.post(
            "/api/v1/intake/events",
            json=EVENT,
        )

    assert (
        first.status_code
        == 202
    )

    assert (
        second.status_code
        == 202
    )

    assert (
        len(text_calls)
        == 1
    )

    assert (
        len(pdf_calls)
        == 1
    )

    with Session(
        bind=test_engine
    ) as database:

        jobs = (
            database.execute(
                select(
                    AnalysisJobRecord
                )
            )
            .scalars()
            .all()
        )

        assert (
            len(jobs)
            == 2
        )