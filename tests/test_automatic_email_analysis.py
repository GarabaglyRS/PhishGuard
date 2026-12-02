# from __future__ import annotations

# import hashlib

# from copy import deepcopy
# from pathlib import Path
# from types import SimpleNamespace

# import pytest

# from sqlalchemy import create_engine
# from sqlalchemy.orm import Session
# from sqlalchemy.pool import StaticPool

# from app.db.base import Base
# from app.db.models.analysis import (
#     AnalysisJobRecord,
# )
# from app.db.models.security_event import (
#     SecurityEventRecord,
# )
# from app.intake.schemas import (
#     parse_normalized_event,
# )
# from app.services.automatic_email_analysis_job_service import (
#     SYSTEM_AUTOMATION_OWNER_SESSION_ID,
#     prepare_automatic_email_analysis_job,
#     run_automatic_email_analysis_job,
# )
# from app.services.automatic_email_artifact_service import (
#     AutomaticEmailArtifactError,
#     resolve_collector_eml_artifact,
# )
# from app.services.security_event_service import (
#     create_security_event,
# )


# test_engine = create_engine(
#     "sqlite+pysqlite:///:memory:",
#     connect_args={
#         "check_same_thread": False,
#     },
#     poolclass=StaticPool,
# )


# Base.metadata.create_all(
#     bind=test_engine
# )


# EMAIL_EVENT = {
#     "schema_version": "1.0",

#     "event_id": (
#         "81111111-1111-4111-"
#         "8111-111111111111"
#     ),

#     "channel": "email",

#     "source_system": (
#         "mail_collector_demo"
#     ),

#     "event_type": "message",

#     "occurred_at": (
#         "2026-09-12T12:30:00Z"
#     ),

#     "sender": {
#         "address": (
#             "sender@example.test"
#         ),
#         "is_external": True,
#     },

#     "recipients": [
#         {
#             "id": "employee-202",
#             "address": (
#                 "employee@company.test"
#             ),
#         }
#     ],

#     "context": {
#         "mailbox_id": "mailbox-12",
#     },

#     "payload": {
#         "format": "eml",
#     },

#     "artifacts": [
#         {
#             "artifact_id": (
#                 "82222222-2222-4222-"
#                 "8222-222222222222"
#             ),

#             "type": "eml",

#             "ref": (
#                 "collector://email/"
#                 "message.eml"
#             ),

#             "content_type": (
#                 "message/rfc822"
#             ),
#         }
#     ],
# }


# def clear_database() -> None:
#     with Session(
#         bind=test_engine
#     ) as database:

#         database.query(
#             SecurityEventRecord
#         ).delete()

#         database.query(
#             AnalysisJobRecord
#         ).delete()

#         database.commit()


# def test_demo_artifact_resolver(
#     tmp_path: Path,
# ) -> None:
#     raw_eml = (
#         b"From: test@example.test\r\n"
#         b"To: employee@company.test\r\n"
#         b"Subject: Test\r\n"
#         b"\r\n"
#         b"Hello\r\n"
#     )

#     path = (
#         tmp_path
#         / "message.eml"
#     )

#     path.write_bytes(
#         raw_eml
#     )

#     sha256 = hashlib.sha256(
#         raw_eml
#     ).hexdigest()

#     result = (
#         resolve_collector_eml_artifact(
#             ref=(
#                 "collector://email/"
#                 "message.eml"
#             ),
#             expected_sha256=sha256,
#             expected_size_bytes=(
#                 len(raw_eml)
#             ),
#             fixtures_root=tmp_path,
#         )
#     )

#     assert result == raw_eml


# def test_demo_artifact_resolver_rejects_hash_mismatch(
#     tmp_path: Path,
# ) -> None:
#     path = (
#         tmp_path
#         / "message.eml"
#     )

#     path.write_bytes(
#         b"test"
#     )

#     with pytest.raises(
#         AutomaticEmailArtifactError
#     ):
#         resolve_collector_eml_artifact(
#             ref=(
#                 "collector://email/"
#                 "message.eml"
#             ),
#             expected_sha256=(
#                 "0" * 64
#             ),
#             fixtures_root=tmp_path,
#         )


# def test_demo_artifact_resolver_rejects_path_traversal(
#     tmp_path: Path,
# ) -> None:
#     with pytest.raises(
#         AutomaticEmailArtifactError
#     ):
#         resolve_collector_eml_artifact(
#             ref=(
#                 "collector://email/"
#                 "../secret.eml"
#             ),
#             fixtures_root=tmp_path,
#         )


# def test_prepare_automatic_email_job() -> None:
#     clear_database()

#     event = parse_normalized_event(
#         deepcopy(
#             EMAIL_EVENT
#         )
#     )

#     with Session(
#         bind=test_engine
#     ) as database:

#         security_result = (
#             create_security_event(
#                 database=database,
#                 event=event,
#             )
#         )

#         preparation = (
#             prepare_automatic_email_analysis_job(
#                 database=database,
#                 security_event=(
#                     security_result.record
#                 ),
#                 event=event,
#             )
#         )

#         assert (
#             preparation.created
#             is True
#         )

#         security_event = database.get(
#             SecurityEventRecord,
#             security_result.record.id,
#         )

#         assert security_event is not None

#         assert (
#             security_event.processing_status
#             == "queued_fast"
#         )

#         assert (
#             security_event.routing_status
#             == "not_applicable"
#         )

#         assert (
#             security_event.routing_risk_score
#             is None
#         )

#         assert (
#             security_event.primary_analysis_job_id
#             == preparation.job_id
#         )

#         job = database.get(
#             AnalysisJobRecord,
#             preparation.job_id,
#         )

#         assert job is not None

#         assert (
#             job.owner_session_id
#             == SYSTEM_AUTOMATION_OWNER_SESSION_ID
#         )

#         assert (
#             job.analysis_type
#             == "email"
#         )

#         assert (
#             job.mode
#             == "automatic"
#         )


# def test_prepare_is_idempotent() -> None:
#     clear_database()

#     event = parse_normalized_event(
#         deepcopy(
#             EMAIL_EVENT
#         )
#     )

#     with Session(
#         bind=test_engine
#     ) as database:

#         security_result = (
#             create_security_event(
#                 database=database,
#                 event=event,
#             )
#         )

#         first = (
#             prepare_automatic_email_analysis_job(
#                 database=database,
#                 security_event=(
#                     security_result.record
#                 ),
#                 event=event,
#             )
#         )

#         second = (
#             prepare_automatic_email_analysis_job(
#                 database=database,
#                 security_event=(
#                     security_result.record
#                 ),
#                 event=event,
#             )
#         )

#         assert (
#             first.created
#             is True
#         )

#         assert (
#             second.created
#             is False
#         )

#         assert (
#             first.job_id
#             == second.job_id
#         )


# def test_automatic_email_job_updates_security_event(
#     monkeypatch,
# ) -> None:
#     clear_database()

#     event = parse_normalized_event(
#         deepcopy(
#             EMAIL_EVENT
#         )
#     )

#     with Session(
#         bind=test_engine
#     ) as database:

#         security_result = (
#             create_security_event(
#                 database=database,
#                 event=event,
#             )
#         )

#         preparation = (
#             prepare_automatic_email_analysis_job(
#                 database=database,
#                 security_event=(
#                     security_result.record
#                 ),
#                 event=event,
#             )
#         )

#         security_event_id = (
#             security_result.record.id
#         )

#         job_id = preparation.job_id

#     monkeypatch.setattr(
#         (
#             "app.services."
#             "automatic_email_analysis_job_service."
#             "resolve_collector_eml_artifact"
#         ),
#         lambda **kwargs: b"test-eml",
#     )

#     fake_result = SimpleNamespace(
#         score=61,
#         risk_level="high",
#     )

#     monkeypatch.setattr(
#         (
#             "app.services."
#             "automatic_email_analysis_job_service."
#             "analyze_email"
#         ),
#         lambda raw_eml: fake_result,
#     )

#     fake_record_id = (
#         "89999999-9999-4999-"
#         "8999-999999999999"
#     )

#     monkeypatch.setattr(
#         (
#             "app.services."
#             "automatic_email_analysis_job_service."
#             "save_email_analysis"
#         ),
#         lambda **kwargs: SimpleNamespace(
#             id=fake_record_id
#         ),
#     )

#     run_automatic_email_analysis_job(
#         bind=test_engine,
#         security_event_id=(
#             security_event_id
#         ),
#         job_id=job_id,
#         artifact={
#             "ref": (
#                 "collector://email/"
#                 "message.eml"
#             ),
#             "sha256": None,
#             "size_bytes": None,
#         },
#     )

#     with Session(
#         bind=test_engine
#     ) as database:

#         security_event = database.get(
#             SecurityEventRecord,
#             security_event_id,
#         )

#         assert security_event is not None

#         assert (
#             security_event.processing_status
#             == "fast_completed"
#         )

#         assert (
#             security_event.fast_risk_score
#             == 61
#         )

#         assert (
#             security_event.fast_risk_level
#             == "high"
#         )

#         assert (
#             security_event.decision
#             is None
#         )

#         job = database.get(
#             AnalysisJobRecord,
#             job_id,
#         )

#         assert job is not None

#         assert (
#             job.status
#             == "completed"
#         )

#         assert (
#             job.result_record_id
#             == fake_record_id
#         )

#         assert (
#             job.result_score
#             == 61
#         )

#         assert (
#             job.result_risk_level
#             == "high"
#         )


# def test_automatic_email_job_failure_is_recorded(
#     monkeypatch,
# ) -> None:
#     clear_database()

#     data = deepcopy(
#         EMAIL_EVENT
#     )

#     data["event_id"] = (
#         "83333333-3333-4333-"
#         "8333-333333333333"
#     )

#     event = parse_normalized_event(
#         data
#     )

#     with Session(
#         bind=test_engine
#     ) as database:

#         security_result = (
#             create_security_event(
#                 database=database,
#                 event=event,
#             )
#         )

#         preparation = (
#             prepare_automatic_email_analysis_job(
#                 database=database,
#                 security_event=(
#                     security_result.record
#                 ),
#                 event=event,
#             )
#         )

#         security_event_id = (
#             security_result.record.id
#         )

#         job_id = preparation.job_id

#     def fail_resolver(
#         **kwargs,
#     ):
#         raise AutomaticEmailArtifactError(
#             "test failure"
#         )

#     monkeypatch.setattr(
#         (
#             "app.services."
#             "automatic_email_analysis_job_service."
#             "resolve_collector_eml_artifact"
#         ),
#         fail_resolver,
#     )

#     run_automatic_email_analysis_job(
#         bind=test_engine,
#         security_event_id=(
#             security_event_id
#         ),
#         job_id=job_id,
#         artifact={
#             "ref": (
#                 "collector://email/"
#                 "message.eml"
#             ),
#         },
#     )

#     with Session(
#         bind=test_engine
#     ) as database:

#         security_event = database.get(
#             SecurityEventRecord,
#             security_event_id,
#         )

#         assert security_event is not None

#         assert (
#             security_event.processing_status
#             == "failed"
#         )

#         assert (
#             security_event.fast_risk_score
#             is None
#         )

#         assert (
#             security_event.error_message
#             is not None
#         )

#         job = database.get(
#             AnalysisJobRecord,
#             job_id,
#         )

#         assert job is not None

#         assert (
#             job.status
#             == "failed"
#         )


from __future__ import annotations

import hashlib

from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace

import pytest

from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.db.models.analysis import (
    AnalysisJobRecord,
)
from app.db.models.security_event import (
    SecurityEventRecord,
)
from app.intake.schemas import (
    parse_normalized_event,
)
from app.services.automatic_email_analysis_job_service import (
    SYSTEM_AUTOMATION_OWNER_SESSION_ID,
    prepare_automatic_email_analysis_job,
    run_automatic_email_analysis_job,
)
from app.services.automatic_email_artifact_service import (
    AutomaticEmailArtifactError,
    resolve_collector_eml_artifact,
)
from app.services.security_event_service import (
    create_security_event,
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


EMAIL_EVENT = {
    "schema_version": "1.0",

    "event_id": (
        "81111111-1111-4111-"
        "8111-111111111111"
    ),

    "channel": "email",

    "source_system": (
        "mail_collector_demo"
    ),

    "event_type": "message",

    "occurred_at": (
        "2026-09-12T12:30:00Z"
    ),

    "sender": {
        "address": (
            "sender@example.test"
        ),

        "is_external": True,
    },

    "recipients": [
        {
            "id": "employee-202",

            "address": (
                "employee@company.test"
            ),
        }
    ],

    "context": {
        "mailbox_id": "mailbox-12",
    },

    "payload": {
        "format": "eml",
    },

    "artifacts": [
        {
            "artifact_id": (
                "82222222-2222-4222-"
                "8222-222222222222"
            ),

            "type": "eml",

            "ref": (
                "collector://email/"
                "message.eml"
            ),

            "content_type": (
                "message/rfc822"
            ),
        }
    ],
}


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


def test_demo_artifact_resolver(
    tmp_path: Path,
) -> None:

    raw_eml = (
        b"From: test@example.test\r\n"
        b"To: employee@company.test\r\n"
        b"Subject: Test\r\n"
        b"\r\n"
        b"Hello\r\n"
    )

    path = (
        tmp_path
        / "message.eml"
    )

    path.write_bytes(
        raw_eml
    )

    sha256 = hashlib.sha256(
        raw_eml
    ).hexdigest()

    result = (
        resolve_collector_eml_artifact(
            ref=(
                "collector://email/"
                "message.eml"
            ),

            expected_sha256=sha256,

            expected_size_bytes=(
                len(raw_eml)
            ),

            fixtures_root=tmp_path,
        )
    )

    assert result == raw_eml


def test_demo_artifact_resolver_rejects_hash_mismatch(
    tmp_path: Path,
) -> None:

    path = (
        tmp_path
        / "message.eml"
    )

    path.write_bytes(
        b"test"
    )

    with pytest.raises(
        AutomaticEmailArtifactError
    ):

        resolve_collector_eml_artifact(
            ref=(
                "collector://email/"
                "message.eml"
            ),

            expected_sha256=(
                "0" * 64
            ),

            fixtures_root=tmp_path,
        )


def test_demo_artifact_resolver_rejects_path_traversal(
    tmp_path: Path,
) -> None:

    with pytest.raises(
        AutomaticEmailArtifactError
    ):

        resolve_collector_eml_artifact(
            ref=(
                "collector://email/"
                "../secret.eml"
            ),

            fixtures_root=tmp_path,
        )


def _prepare_job(
    *,
    event_id: str,
) -> tuple[str, str]:

    data = deepcopy(
        EMAIL_EVENT
    )

    data["event_id"] = (
        event_id
    )

    event = parse_normalized_event(
        data
    )

    with Session(
        bind=test_engine
    ) as database:

        security_result = (
            create_security_event(
                database=database,
                event=event,
            )
        )

        preparation = (
            prepare_automatic_email_analysis_job(
                database=database,

                security_event=(
                    security_result.record
                ),

                event=event,
            )
        )

        return (
            security_result.record.id,
            preparation.job_id,
        )


def _run_fake_email_job(
    *,
    monkeypatch,
    event_id: str,
    score: int,
    risk_level: str,
) -> str:

    (
        security_event_id,
        job_id,
    ) = _prepare_job(
        event_id=event_id
    )

    monkeypatch.setattr(
        (
            "app.services."
            "automatic_email_analysis_job_service."
            "resolve_collector_eml_artifact"
        ),

        lambda **kwargs: b"test-eml",
    )

    fake_result = SimpleNamespace(
        score=score,
        risk_level=risk_level,
    )

    monkeypatch.setattr(
        (
            "app.services."
            "automatic_email_analysis_job_service."
            "analyze_email"
        ),

        lambda raw_eml: fake_result,
    )

    fake_record_id = (
        "89999999-9999-4999-"
        "8999-999999999999"
    )

    monkeypatch.setattr(
        (
            "app.services."
            "automatic_email_analysis_job_service."
            "save_email_analysis"
        ),

        lambda **kwargs: (
            SimpleNamespace(
                id=fake_record_id
            )
        ),
    )

    run_automatic_email_analysis_job(
        bind=test_engine,

        security_event_id=(
            security_event_id
        ),

        job_id=job_id,

        artifact={
            "ref": (
                "collector://email/"
                "message.eml"
            ),

            "sha256": None,

            "size_bytes": None,
        },
    )

    return security_event_id


def test_prepare_automatic_email_job() -> None:

    clear_database()

    event = parse_normalized_event(
        deepcopy(
            EMAIL_EVENT
        )
    )

    with Session(
        bind=test_engine
    ) as database:

        security_result = (
            create_security_event(
                database=database,
                event=event,
            )
        )

        preparation = (
            prepare_automatic_email_analysis_job(
                database=database,

                security_event=(
                    security_result.record
                ),

                event=event,
            )
        )

        assert (
            preparation.created
            is True
        )

        security_event = database.get(
            SecurityEventRecord,
            security_result.record.id,
        )

        assert security_event is not None

        assert (
            security_event.processing_status
            == "queued_fast"
        )

        assert (
            security_event.routing_status
            == "not_applicable"
        )

        assert (
            security_event.routing_risk_score
            is None
        )

        assert (
            security_event
            .primary_analysis_job_id
            == preparation.job_id
        )

        job = database.get(
            AnalysisJobRecord,
            preparation.job_id,
        )

        assert job is not None

        assert (
            job.owner_session_id
            == SYSTEM_AUTOMATION_OWNER_SESSION_ID
        )

        assert (
            job.analysis_type
            == "email"
        )

        assert (
            job.mode
            == "automatic"
        )


def test_prepare_is_idempotent() -> None:

    clear_database()

    event = parse_normalized_event(
        deepcopy(
            EMAIL_EVENT
        )
    )

    with Session(
        bind=test_engine
    ) as database:

        security_result = (
            create_security_event(
                database=database,
                event=event,
            )
        )

        first = (
            prepare_automatic_email_analysis_job(
                database=database,

                security_event=(
                    security_result.record
                ),

                event=event,
            )
        )

        second = (
            prepare_automatic_email_analysis_job(
                database=database,

                security_event=(
                    security_result.record
                ),

                event=event,
            )
        )

        assert first.created is True
        assert second.created is False
        assert first.job_id == second.job_id


def test_low_email_is_allowed(
    monkeypatch,
) -> None:

    clear_database()

    security_event_id = (
        _run_fake_email_job(
            monkeypatch=monkeypatch,

            event_id=(
                "84444444-4444-4444-"
                "8444-444444444444"
            ),

            score=3,

            risk_level="low",
        )
    )

    with Session(
        bind=test_engine
    ) as database:

        record = database.get(
            SecurityEventRecord,
            security_event_id,
        )

        assert record is not None

        assert (
            record.processing_status
            == "fast_completed"
        )

        assert (
            record.fast_risk_score
            == 3
        )

        assert (
            record.decision
            == "allowed"
        )

        assert (
            record.decision_reasons[0]["code"]
            == "low_fast_risk"
        )

        assert (
            record.evaluated_at
            is not None
        )


def test_medium_email_requires_soc_review(
    monkeypatch,
) -> None:

    clear_database()

    security_event_id = (
        _run_fake_email_job(
            monkeypatch=monkeypatch,

            event_id=(
                "85555555-5555-4555-"
                "8555-555555555555"
            ),

            score=47,

            risk_level="medium",
        )
    )

    with Session(
        bind=test_engine
    ) as database:

        record = database.get(
            SecurityEventRecord,
            security_event_id,
        )

        assert record is not None

        assert (
            record.decision
            == "soc_review"
        )

        assert (
            record.decision_reasons[0]["code"]
            == "medium_fast_risk"
        )


def test_high_email_requires_action(
    monkeypatch,
) -> None:

    clear_database()

    security_event_id = (
        _run_fake_email_job(
            monkeypatch=monkeypatch,

            event_id=(
                "86666666-6666-4666-"
                "8666-666666666666"
            ),

            score=80,

            risk_level="high",
        )
    )

    with Session(
        bind=test_engine
    ) as database:

        record = database.get(
            SecurityEventRecord,
            security_event_id,
        )

        assert record is not None

        assert (
            record.fast_risk_score
            == 80
        )

        assert (
            record.fast_risk_level
            == "high"
        )

        assert (
            record.decision
            == "action_required"
        )

        assert (
            record.decision_reasons[0]["code"]
            == "high_fast_risk"
        )


def test_email_failure_requires_soc_review(
    monkeypatch,
) -> None:

    clear_database()

    (
        security_event_id,
        job_id,
    ) = _prepare_job(
        event_id=(
            "87777777-7777-4777-"
            "8777-777777777777"
        )
    )

    def fail_resolver(
        **kwargs,
    ):
        raise AutomaticEmailArtifactError(
            "test failure"
        )

    monkeypatch.setattr(
        (
            "app.services."
            "automatic_email_analysis_job_service."
            "resolve_collector_eml_artifact"
        ),

        fail_resolver,
    )

    run_automatic_email_analysis_job(
        bind=test_engine,

        security_event_id=(
            security_event_id
        ),

        job_id=job_id,

        artifact={
            "ref": (
                "collector://email/"
                "message.eml"
            ),
        },
    )

    with Session(
        bind=test_engine
    ) as database:

        record = database.get(
            SecurityEventRecord,
            security_event_id,
        )

        assert record is not None

        assert (
            record.processing_status
            == "failed"
        )

        assert (
            record.fast_risk_score
            is None
        )

        assert (
            record.decision
            == "soc_review"
        )

        assert (
            record.decision_reasons[0]["code"]
            == "processing_error"
        )

        assert (
            record.evaluated_at
            is not None
        )

        job = database.get(
            AnalysisJobRecord,
            job_id,
        )

        assert job is not None

        assert (
            job.status
            == "failed"
        )