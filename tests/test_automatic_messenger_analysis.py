# from __future__ import annotations

# from copy import deepcopy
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
#     NormalizedMessengerEvent,
#     parse_normalized_event,
# )
# from app.services.automatic_messenger_analysis_job_service import (
#     SYSTEM_AUTOMATION_OWNER_SESSION_ID,
#     prepare_automatic_messenger_analysis_job,
#     run_automatic_messenger_analysis_job,
# )
# from app.services.messenger_routing_service import (
#     apply_messenger_routing,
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


# BASE_EVENT = {
#     "schema_version": "1.0",

#     "event_id": (
#         "71111111-1111-4111-"
#         "8111-111111111111"
#     ),

#     "channel": (
#         "corporate_messenger"
#     ),

#     "source_system": (
#         "messenger_demo"
#     ),

#     "event_type": "message",

#     "occurred_at": (
#         "2026-09-13T18:00:00+03:00"
#     ),

#     "sender": {
#         "id": "employee-142",
#         "is_external": False,
#     },

#     "recipients": [
#         {
#             "id": "employee-088",
#         }
#     ],

#     "context": {
#         "conversation_id": (
#             "chat-demo"
#         ),

#         "previous_interaction_count": 84,

#         "days_since_last_interaction": 1,

#         "is_group_chat": False,
#     },

#     "payload": {
#         "format": "text",

#         "text": (
#             "Срочно перейди по ссылке "
#             "https://account-check.example.test/login "
#             "и подтверди пароль, иначе "
#             "доступ сегодня заблокируют."
#         ),
#     },

#     "artifacts": [],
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


# def parse_event(
#     data: dict,
# ) -> NormalizedMessengerEvent:

#     event = parse_normalized_event(
#         data
#     )

#     assert isinstance(
#         event,
#         NormalizedMessengerEvent,
#     )

#     return event


# def create_routed_event(
#     *,
#     database: Session,
#     data: dict,
# ) -> tuple[
#     NormalizedMessengerEvent,
#     SecurityEventRecord,
# ]:

#     event = parse_event(
#         data
#     )

#     security_result = (
#         create_security_event(
#             database=database,
#             event=event,
#         )
#     )

#     apply_messenger_routing(
#         database=database,

#         security_event=(
#             security_result.record
#         ),

#         event=event,
#     )

#     record = database.get(
#         SecurityEventRecord,
#         security_result.record.id,
#     )

#     assert record is not None

#     return (
#         event,
#         record,
#     )


# def test_analysis_required_creates_automatic_text_job() -> None:

#     clear_database()

#     with Session(
#         bind=test_engine
#     ) as database:

#         (
#             event,
#             security_event,
#         ) = create_routed_event(
#             database=database,
#             data=deepcopy(
#                 BASE_EVENT
#             ),
#         )

#         assert (
#             security_event.routing_status
#             == "analysis_required"
#         )

#         assert (
#             security_event.routing_risk_score
#             == 75
#         )

#         preparation = (
#             prepare_automatic_messenger_analysis_job(
#                 database=database,

#                 security_event=(
#                     security_event
#                 ),

#                 event=event,
#             )
#         )

#         assert (
#             preparation.created
#             is True
#         )

#         record = database.get(
#             SecurityEventRecord,
#             security_event.id,
#         )

#         assert record is not None

#         assert (
#             record.processing_status
#             == "queued_fast"
#         )

#         assert (
#             record.routing_risk_score
#             == 75
#         )

#         assert (
#             record.primary_analysis_job_id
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
#             == "text"
#         )

#         assert (
#             job.mode
#             == "automatic"
#         )


# def test_filtered_message_does_not_allow_full_analysis() -> None:

#     clear_database()

#     data = deepcopy(
#         BASE_EVENT
#     )

#     data["event_id"] = (
#         "72222222-2222-4222-"
#         "8222-222222222222"
#     )

#     data["payload"]["text"] = (
#         "Привет. Совещание "
#         "перенесли на 16:00."
#     )

#     with Session(
#         bind=test_engine
#     ) as database:

#         (
#             event,
#             security_event,
#         ) = create_routed_event(
#             database=database,
#             data=data,
#         )

#         assert (
#             security_event.routing_status
#             == "filtered"
#         )

#         assert (
#             security_event.routing_risk_score
#             == 0
#         )

#         with pytest.raises(
#             ValueError
#         ):
#             prepare_automatic_messenger_analysis_job(
#                 database=database,

#                 security_event=(
#                     security_event
#                 ),

#                 event=event,
#             )

#         jobs = (
#             database.query(
#                 AnalysisJobRecord
#             )
#             .all()
#         )

#         assert jobs == []


# def test_first_contact_can_create_full_analysis_job() -> None:

#     clear_database()

#     data = deepcopy(
#         BASE_EVENT
#     )

#     data["event_id"] = (
#         "73333333-3333-4333-"
#         "8333-333333333333"
#     )

#     data["context"][
#         "previous_interaction_count"
#     ] = 0

#     data["context"][
#         "days_since_last_interaction"
#     ] = None

#     data["payload"]["text"] = (
#         "Здравствуйте. Я новый "
#         "сотрудник отдела кадров. "
#         "Завтра нужно подойти "
#         "в кабинет 304."
#     )

#     with Session(
#         bind=test_engine
#     ) as database:

#         (
#             event,
#             security_event,
#         ) = create_routed_event(
#             database=database,
#             data=data,
#         )

#         assert (
#             security_event.routing_risk_score
#             == 30
#         )

#         assert (
#             security_event.routing_status
#             == "analysis_required"
#         )

#         preparation = (
#             prepare_automatic_messenger_analysis_job(
#                 database=database,

#                 security_event=(
#                     security_event
#                 ),

#                 event=event,
#             )
#         )

#         assert (
#             preparation.created
#             is True
#         )


# def test_prepare_is_idempotent() -> None:

#     clear_database()

#     with Session(
#         bind=test_engine
#     ) as database:

#         (
#             event,
#             security_event,
#         ) = create_routed_event(
#             database=database,
#             data=deepcopy(
#                 BASE_EVENT
#             ),
#         )

#         first = (
#             prepare_automatic_messenger_analysis_job(
#                 database=database,

#                 security_event=(
#                     security_event
#                 ),

#                 event=event,
#             )
#         )

#         second = (
#             prepare_automatic_messenger_analysis_job(
#                 database=database,

#                 security_event=(
#                     security_event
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

#         jobs = (
#             database.query(
#                 AnalysisJobRecord
#             )
#             .all()
#         )

#         assert (
#             len(jobs)
#             == 1
#         )


# def test_worker_saves_fast_result_without_changing_routing(
#     monkeypatch,
# ) -> None:

#     clear_database()

#     with Session(
#         bind=test_engine
#     ) as database:

#         (
#             event,
#             security_event,
#         ) = create_routed_event(
#             database=database,
#             data=deepcopy(
#                 BASE_EVENT
#             ),
#         )

#         preparation = (
#             prepare_automatic_messenger_analysis_job(
#                 database=database,

#                 security_event=(
#                     security_event
#                 ),

#                 event=event,
#             )
#         )

#         security_event_id = (
#             security_event.id
#         )

#         job_id = (
#             preparation.job_id
#         )

#         raw_text = (
#             event.payload.text
#             or ""
#         )

#     fake_result = SimpleNamespace(
#         score=68,
#         risk_level="high",
#     )

#     monkeypatch.setattr(
#         (
#             "app.services."
#             "automatic_messenger_analysis_job_service."
#             "analyze_text"
#         ),

#         lambda raw_text: (
#             fake_result
#         ),
#     )

#     fake_record_id = (
#         "74444444-4444-4444-"
#         "8444-444444444444"
#     )

#     monkeypatch.setattr(
#         (
#             "app.services."
#             "automatic_messenger_analysis_job_service."
#             "save_text_analysis"
#         ),

#         lambda **kwargs: (
#             SimpleNamespace(
#                 id=fake_record_id
#             )
#         ),
#     )

#     run_automatic_messenger_analysis_job(
#         bind=test_engine,

#         security_event_id=(
#             security_event_id
#         ),

#         job_id=job_id,

#         raw_text=raw_text,
#     )

#     with Session(
#         bind=test_engine
#     ) as database:

#         record = database.get(
#             SecurityEventRecord,
#             security_event_id,
#         )

#         assert record is not None

#         assert (
#             record.processing_status
#             == "fast_completed"
#         )

#         # Routing остаётся отдельным.
#         assert (
#             record.routing_risk_score
#             == 75
#         )

#         assert (
#             record.routing_status
#             == "analysis_required"
#         )

#         # Это отдельный phishing risk.
#         assert (
#             record.fast_risk_score
#             == 68
#         )

#         assert (
#             record.fast_risk_level
#             == "high"
#         )

#         assert (
#             record.decision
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
#             == 68
#         )

#         assert (
#             job.result_risk_level
#             == "high"
#         )


# def test_worker_failure_is_recorded(
#     monkeypatch,
# ) -> None:

#     clear_database()

#     data = deepcopy(
#         BASE_EVENT
#     )

#     data["event_id"] = (
#         "75555555-5555-4555-"
#         "8555-555555555555"
#     )

#     with Session(
#         bind=test_engine
#     ) as database:

#         (
#             event,
#             security_event,
#         ) = create_routed_event(
#             database=database,
#             data=data,
#         )

#         preparation = (
#             prepare_automatic_messenger_analysis_job(
#                 database=database,

#                 security_event=(
#                     security_event
#                 ),

#                 event=event,
#             )
#         )

#         security_event_id = (
#             security_event.id
#         )

#         job_id = (
#             preparation.job_id
#         )

#         raw_text = (
#             event.payload.text
#             or ""
#         )

#     def fail_analysis(
#         raw_text: str,
#     ):
#         raise RuntimeError(
#             "test failure"
#         )

#     monkeypatch.setattr(
#         (
#             "app.services."
#             "automatic_messenger_analysis_job_service."
#             "analyze_text"
#         ),

#         fail_analysis,
#     )

#     run_automatic_messenger_analysis_job(
#         bind=test_engine,

#         security_event_id=(
#             security_event_id
#         ),

#         job_id=job_id,

#         raw_text=raw_text,
#     )

#     with Session(
#         bind=test_engine
#     ) as database:

#         record = database.get(
#             SecurityEventRecord,
#             security_event_id,
#         )

#         assert record is not None

#         assert (
#             record.processing_status
#             == "failed"
#         )

#         assert (
#             record.fast_risk_score
#             is None
#         )

#         # Routing не теряется даже
#         # при ошибке тяжёлого анализа.
#         assert (
#             record.routing_risk_score
#             == 75
#         )

#         assert (
#             record.routing_status
#             == "analysis_required"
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


# def test_raw_message_text_is_not_stored_in_security_event() -> None:

#     clear_database()

#     secret_text = (
#         "Срочно открой ссылку "
#         "https://example.test/private "
#         "и введи пароль SECRET-123."
#     )

#     data = deepcopy(
#         BASE_EVENT
#     )

#     data["event_id"] = (
#         "76666666-6666-4666-"
#         "8666-666666666666"
#     )

#     data["payload"]["text"] = (
#         secret_text
#     )

#     with Session(
#         bind=test_engine
#     ) as database:

#         (
#             event,
#             security_event,
#         ) = create_routed_event(
#             database=database,
#             data=data,
#         )

#         assert (
#             event.payload.text
#             == secret_text
#         )

#         record = database.get(
#             SecurityEventRecord,
#             security_event.id,
#         )

#         assert record is not None

#         stored_representation = str(
#             {
#                 "routing_reasons": (
#                     record.routing_reasons
#                 ),

#                 "error_message": (
#                     record.error_message
#                 ),

#                 "source_system": (
#                     record.source_system
#                 ),
#             }
#         )

#         assert (
#             secret_text
#             not in stored_representation
#         )

#         assert (
#             "SECRET-123"
#             not in stored_representation
#         )


from __future__ import annotations

from copy import deepcopy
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
    NormalizedMessengerEvent,
    parse_normalized_event,
)
from app.services.automatic_messenger_analysis_job_service import (
    SYSTEM_AUTOMATION_OWNER_SESSION_ID,
    prepare_automatic_messenger_analysis_job,
    run_automatic_messenger_analysis_job,
)
from app.services.messenger_routing_service import (
    apply_messenger_routing,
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


BASE_EVENT = {
    "schema_version": "1.0",

    "event_id": (
        "71111111-1111-4111-"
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
        "2026-09-13T18:00:00+03:00"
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
            "chat-demo"
        ),

        "previous_interaction_count": 84,

        "days_since_last_interaction": 1,

        "is_group_chat": False,
    },

    "payload": {
        "format": "text",

        "text": (
            "Срочно перейди по ссылке "
            "https://account-check.example.test/login "
            "и подтверди пароль, иначе "
            "доступ сегодня заблокируют."
        ),
    },

    "artifacts": [],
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


def parse_event(
    data: dict,
) -> NormalizedMessengerEvent:

    event = parse_normalized_event(
        data
    )

    assert isinstance(
        event,
        NormalizedMessengerEvent,
    )

    return event


def create_routed_event(
    *,
    database: Session,
    data: dict,
) -> tuple[
    NormalizedMessengerEvent,
    SecurityEventRecord,
]:

    event = parse_event(
        data
    )

    security_result = (
        create_security_event(
            database=database,
            event=event,
        )
    )

    apply_messenger_routing(
        database=database,

        security_event=(
            security_result.record
        ),

        event=event,
    )

    record = database.get(
        SecurityEventRecord,
        security_result.record.id,
    )

    assert record is not None

    return (
        event,
        record,
    )


def run_fake_worker(
    *,
    monkeypatch,
    event_id: str,
    score: int,
    risk_level: str,
    artifacts: list[dict] | None = None,
) -> str:

    data = deepcopy(
        BASE_EVENT
    )

    data["event_id"] = (
        event_id
    )

    if artifacts is not None:
        data["artifacts"] = artifacts

    with Session(
        bind=test_engine
    ) as database:

        (
            event,
            security_event,
        ) = create_routed_event(
            database=database,
            data=data,
        )

        preparation = (
            prepare_automatic_messenger_analysis_job(
                database=database,

                security_event=security_event,

                event=event,
            )
        )

        security_event_id = (
            security_event.id
        )

        job_id = (
            preparation.job_id
        )

        raw_text = (
            event.payload.text
            or ""
        )

    fake_result = SimpleNamespace(
        score=score,
        risk_level=risk_level,
    )

    monkeypatch.setattr(
        (
            "app.services."
            "automatic_messenger_analysis_job_service."
            "analyze_text"
        ),

        lambda raw_text: (
            fake_result
        ),
    )

    fake_record_id = (
        "79999999-9999-4999-"
        "8999-999999999999"
    )

    monkeypatch.setattr(
        (
            "app.services."
            "automatic_messenger_analysis_job_service."
            "save_text_analysis"
        ),

        lambda **kwargs: (
            SimpleNamespace(
                id=fake_record_id
            )
        ),
    )

    run_automatic_messenger_analysis_job(
        bind=test_engine,

        security_event_id=(
            security_event_id
        ),

        job_id=job_id,

        raw_text=raw_text,
    )

    return security_event_id


def test_analysis_required_creates_automatic_text_job() -> None:

    clear_database()

    with Session(
        bind=test_engine
    ) as database:

        (
            event,
            security_event,
        ) = create_routed_event(
            database=database,
            data=deepcopy(
                BASE_EVENT
            ),
        )

        assert (
            security_event.routing_status
            == "analysis_required"
        )

        assert (
            security_event.routing_risk_score
            == 75
        )

        preparation = (
            prepare_automatic_messenger_analysis_job(
                database=database,

                security_event=(
                    security_event
                ),

                event=event,
            )
        )

        assert (
            preparation.created
            is True
        )

        record = database.get(
            SecurityEventRecord,
            security_event.id,
        )

        assert record is not None

        assert (
            record.processing_status
            == "queued_fast"
        )

        assert (
            record.routing_risk_score
            == 75
        )

        assert (
            record.primary_analysis_job_id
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
            == "text"
        )

        assert (
            job.mode
            == "automatic"
        )


def test_filtered_message_does_not_allow_full_analysis() -> None:

    clear_database()

    data = deepcopy(
        BASE_EVENT
    )

    data["event_id"] = (
        "72222222-2222-4222-"
        "8222-222222222222"
    )

    data["payload"]["text"] = (
        "Привет. Совещание "
        "перенесли на 16:00."
    )

    with Session(
        bind=test_engine
    ) as database:

        (
            event,
            security_event,
        ) = create_routed_event(
            database=database,
            data=data,
        )

        assert (
            security_event.routing_status
            == "filtered"
        )

        assert (
            security_event.routing_risk_score
            == 0
        )

        assert (
            security_event.decision
            is None
        )

        with pytest.raises(
            ValueError
        ):
            prepare_automatic_messenger_analysis_job(
                database=database,

                security_event=(
                    security_event
                ),

                event=event,
            )

        jobs = (
            database.query(
                AnalysisJobRecord
            )
            .all()
        )

        assert jobs == []


def test_first_contact_can_create_full_analysis_job() -> None:

    clear_database()

    data = deepcopy(
        BASE_EVENT
    )

    data["event_id"] = (
        "73333333-3333-4333-"
        "8333-333333333333"
    )

    data["context"][
        "previous_interaction_count"
    ] = 0

    data["context"][
        "days_since_last_interaction"
    ] = None

    data["payload"]["text"] = (
        "Здравствуйте. Я новый "
        "сотрудник отдела кадров. "
        "Завтра нужно подойти "
        "в кабинет 304."
    )

    with Session(
        bind=test_engine
    ) as database:

        (
            event,
            security_event,
        ) = create_routed_event(
            database=database,
            data=data,
        )

        assert (
            security_event.routing_risk_score
            == 30
        )

        assert (
            security_event.routing_status
            == "analysis_required"
        )

        preparation = (
            prepare_automatic_messenger_analysis_job(
                database=database,

                security_event=(
                    security_event
                ),

                event=event,
            )
        )

        assert (
            preparation.created
            is True
        )


def test_prepare_is_idempotent() -> None:

    clear_database()

    with Session(
        bind=test_engine
    ) as database:

        (
            event,
            security_event,
        ) = create_routed_event(
            database=database,
            data=deepcopy(
                BASE_EVENT
            ),
        )

        first = (
            prepare_automatic_messenger_analysis_job(
                database=database,

                security_event=(
                    security_event
                ),

                event=event,
            )
        )

        second = (
            prepare_automatic_messenger_analysis_job(
                database=database,

                security_event=(
                    security_event
                ),

                event=event,
            )
        )

        assert (
            first.created
            is True
        )

        assert (
            second.created
            is False
        )

        assert (
            first.job_id
            == second.job_id
        )

        jobs = (
            database.query(
                AnalysisJobRecord
            )
            .all()
        )

        assert (
            len(jobs)
            == 1
        )


def test_text_only_low_fast_is_allowed(
    monkeypatch,
) -> None:

    clear_database()

    security_event_id = run_fake_worker(
        monkeypatch=monkeypatch,

        event_id=(
            "74444444-4444-4444-"
            "8444-444444444444"
        ),

        score=12,

        risk_level="low",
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
            == 12
        )

        assert (
            record.decision
            == "allowed"
        )

        assert (
            record.decision_reasons[0][
                "code"
            ]
            == "low_fast_risk"
        )

        assert (
            record.evaluated_at
            is not None
        )


def test_text_only_medium_fast_requires_soc_review(
    monkeypatch,
) -> None:

    clear_database()

    security_event_id = run_fake_worker(
        monkeypatch=monkeypatch,

        event_id=(
            "75555555-5555-4555-"
            "8555-555555555555"
        ),

        score=47,

        risk_level="medium",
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
            record.decision_reasons[0][
                "code"
            ]
            == "medium_fast_risk"
        )


def test_text_only_high_fast_requires_action(
    monkeypatch,
) -> None:

    clear_database()

    security_event_id = run_fake_worker(
        monkeypatch=monkeypatch,

        event_id=(
            "76666666-6666-4666-"
            "8666-666666666666"
        ),

        score=68,

        risk_level="high",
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

        # Routing остаётся отдельной
        # оценкой.
        assert (
            record.routing_risk_score
            == 75
        )

        assert (
            record.routing_status
            == "analysis_required"
        )

        assert (
            record.fast_risk_score
            == 68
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
            record.decision_reasons[0][
                "code"
            ]
            == "high_fast_risk"
        )


def test_text_worker_does_not_decide_before_pdf_pipeline(
    monkeypatch,
) -> None:

    clear_database()

    artifacts = [
        {
            "artifact_id": (
                "77777777-7777-4777-"
                "8777-777777777777"
            ),

            "type": "pdf",

            "ref": (
                "collector://messenger/"
                "decision_test.pdf"
            ),

            "filename": (
                "decision_test.pdf"
            ),

            "content_type": (
                "application/pdf"
            ),

            "sha256": (
                "a" * 64
            ),

            "size_bytes": 123,
        }
    ]

    security_event_id = run_fake_worker(
        monkeypatch=monkeypatch,

        event_id=(
            "78888888-8888-4888-"
            "8888-888888888888"
        ),

        score=68,

        risk_level="high",

        artifacts=artifacts,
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
            record.artifact_count
            == 1
        )

        assert (
            record.fast_risk_score
            == 68
        )

        # Есть PDF:
        # окончательное решение должно
        # дождаться PDF Fast / Deep.
        assert (
            record.decision
            is None
        )

        assert (
            record.decision_reasons
            == []
        )

        assert (
            record.evaluated_at
            is None
        )


def test_worker_failure_requires_soc_review(
    monkeypatch,
) -> None:

    clear_database()

    data = deepcopy(
        BASE_EVENT
    )

    data["event_id"] = (
        "79999999-9999-4999-"
        "8999-999999999991"
    )

    with Session(
        bind=test_engine
    ) as database:

        (
            event,
            security_event,
        ) = create_routed_event(
            database=database,
            data=data,
        )

        preparation = (
            prepare_automatic_messenger_analysis_job(
                database=database,

                security_event=(
                    security_event
                ),

                event=event,
            )
        )

        security_event_id = (
            security_event.id
        )

        job_id = (
            preparation.job_id
        )

        raw_text = (
            event.payload.text
            or ""
        )

    def fail_analysis(
        raw_text: str,
    ):
        raise RuntimeError(
            "test failure"
        )

    monkeypatch.setattr(
        (
            "app.services."
            "automatic_messenger_analysis_job_service."
            "analyze_text"
        ),

        fail_analysis,
    )

    run_automatic_messenger_analysis_job(
        bind=test_engine,

        security_event_id=(
            security_event_id
        ),

        job_id=job_id,

        raw_text=raw_text,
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
            record.routing_risk_score
            == 75
        )

        assert (
            record.routing_status
            == "analysis_required"
        )

        assert (
            record.decision
            == "soc_review"
        )

        assert (
            record.decision_reasons[0][
                "code"
            ]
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


def test_raw_message_text_is_not_stored_in_security_event() -> None:

    clear_database()

    secret_text = (
        "Срочно открой ссылку "
        "https://example.test/private "
        "и введи пароль SECRET-123."
    )

    data = deepcopy(
        BASE_EVENT
    )

    data["event_id"] = (
        "79999999-9999-4999-"
        "8999-999999999992"
    )

    data["payload"]["text"] = (
        secret_text
    )

    with Session(
        bind=test_engine
    ) as database:

        (
            event,
            security_event,
        ) = create_routed_event(
            database=database,
            data=data,
        )

        assert (
            event.payload.text
            == secret_text
        )

        record = database.get(
            SecurityEventRecord,
            security_event.id,
        )

        assert record is not None

        stored_representation = str(
            {
                "routing_reasons": (
                    record.routing_reasons
                ),

                "decision_reasons": (
                    record.decision_reasons
                ),

                "error_message": (
                    record.error_message
                ),

                "source_system": (
                    record.source_system
                ),
            }
        )

        assert (
            secret_text
            not in stored_representation
        )

        assert (
            "SECRET-123"
            not in stored_representation
        )