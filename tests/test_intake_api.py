# # # # from __future__ import annotations

# # # # from copy import deepcopy

# # # # from fastapi import FastAPI
# # # # from fastapi.testclient import (
# # # #     TestClient,
# # # # )

# # # # from app.intake.api import router


# # # # EMAIL_EVENT = {
# # # #     "schema_version": "1.0",

# # # #     "event_id": (
# # # #         "11111111-1111-4111-"
# # # #         "8111-111111111111"
# # # #     ),

# # # #     "channel": "email",

# # # #     "source_system": (
# # # #         "mail_collector_demo"
# # # #     ),

# # # #     "event_type": "message",

# # # #     "occurred_at": (
# # # #         "2026-09-12T12:30:00Z"
# # # #     ),

# # # #     "sender": {
# # # #         "address": (
# # # #             "sender@example.test"
# # # #         ),
# # # #         "is_external": True,
# # # #     },

# # # #     "recipients": [
# # # #         {
# # # #             "id": "employee-202",
# # # #             "address": (
# # # #                 "employee@company.test"
# # # #             ),
# # # #         }
# # # #     ],

# # # #     "context": {
# # # #         "mailbox_id": "mailbox-12",
# # # #     },

# # # #     "payload": {
# # # #         "format": "eml",
# # # #     },

# # # #     "artifacts": [
# # # #         {
# # # #             "artifact_id": (
# # # #                 "22222222-2222-4222-"
# # # #                 "8222-222222222222"
# # # #             ),

# # # #             "type": "eml",

# # # #             "ref": (
# # # #                 "collector://email/"
# # # #                 "message-001.eml"
# # # #             ),

# # # #             "content_type": (
# # # #                 "message/rfc822"
# # # #             ),
# # # #         }
# # # #     ],
# # # # }


# # # # MESSENGER_EVENT = {
# # # #     "schema_version": "1.0",

# # # #     "event_id": (
# # # #         "33333333-3333-4333-"
# # # #         "8333-333333333333"
# # # #     ),

# # # #     "channel": (
# # # #         "corporate_messenger"
# # # #     ),

# # # #     "source_system": (
# # # #         "messenger_demo"
# # # #     ),

# # # #     "event_type": "message",

# # # #     "occurred_at": (
# # # #         "2026-09-12T12:35:00+03:00"
# # # #     ),

# # # #     "sender": {
# # # #         "id": "employee-142",
# # # #         "is_external": False,
# # # #     },

# # # #     "recipients": [
# # # #         {
# # # #             "id": "employee-088",
# # # #         }
# # # #     ],

# # # #     "context": {
# # # #         "conversation_id": "chat-44",
# # # #         "previous_interaction_count": 27,
# # # #         "days_since_last_interaction": 2,
# # # #         "is_group_chat": False,
# # # #     },

# # # #     "payload": {
# # # #         "format": "text",
# # # #         "text": (
# # # #             "Привет. Посмотри, пожалуйста, "
# # # #             "документ перед встречей."
# # # #         ),
# # # #     },

# # # #     "artifacts": [],
# # # # }


# # # # def create_test_client() -> (
# # # #     TestClient
# # # # ):
# # # #     app = FastAPI()

# # # #     app.include_router(
# # # #         router
# # # #     )

# # # #     return TestClient(
# # # #         app
# # # #     )


# # # # def test_email_event_is_accepted() -> None:
# # # #     with create_test_client() as client:
# # # #         response = client.post(
# # # #             "/api/v1/intake/events",
# # # #             json=EMAIL_EVENT,
# # # #         )

# # # #     assert (
# # # #         response.status_code
# # # #         == 202
# # # #     )

# # # #     assert response.json() == {
# # # #         "accepted": True,

# # # #         "event_id": (
# # # #             "11111111-1111-4111-"
# # # #             "8111-111111111111"
# # # #         ),

# # # #         "channel": "email",

# # # #         "source_system": (
# # # #             "mail_collector_demo"
# # # #         ),

# # # #         "processing_status": (
# # # #             "accepted"
# # # #         ),

# # # #         "schema_version": "1.0",
# # # #     }


# # # # def test_messenger_event_is_accepted() -> None:
# # # #     with create_test_client() as client:
# # # #         response = client.post(
# # # #             "/api/v1/intake/events",
# # # #             json=MESSENGER_EVENT,
# # # #         )

# # # #     assert (
# # # #         response.status_code
# # # #         == 202
# # # #     )

# # # #     data = response.json()

# # # #     assert (
# # # #         data["accepted"]
# # # #         is True
# # # #     )

# # # #     assert (
# # # #         data["channel"]
# # # #         == "corporate_messenger"
# # # #     )

# # # #     assert (
# # # #         data["source_system"]
# # # #         == "messenger_demo"
# # # #     )


# # # # def test_response_does_not_echo_payload() -> None:
# # # #     """
# # # #     Intake API подтверждает приём,
# # # #     но не возвращает текст сообщения,
# # # #     sender/recipients или artifact ref.
# # # #     """

# # # #     with create_test_client() as client:
# # # #         response = client.post(
# # # #             "/api/v1/intake/events",
# # # #             json=MESSENGER_EVENT,
# # # #         )

# # # #     assert (
# # # #         response.status_code
# # # #         == 202
# # # #     )

# # # #     data = response.json()

# # # #     assert set(
# # # #         data.keys()
# # # #     ) == {
# # # #         "accepted",
# # # #         "event_id",
# # # #         "channel",
# # # #         "source_system",
# # # #         "processing_status",
# # # #         "schema_version",
# # # #     }

# # # #     assert (
# # # #         "payload"
# # # #         not in data
# # # #     )

# # # #     assert (
# # # #         "sender"
# # # #         not in data
# # # #     )

# # # #     assert (
# # # #         "recipients"
# # # #         not in data
# # # #     )

# # # #     assert (
# # # #         "artifacts"
# # # #         not in data
# # # #     )


# # # # def test_collection_module_cannot_send_risk() -> None:
# # # #     """
# # # #     Collection Module не определяет
# # # #     phishing risk и routing risk.
# # # #     """

# # # #     data = deepcopy(
# # # #         MESSENGER_EVENT
# # # #     )

# # # #     data["routing_risk_score"] = 95
# # # #     data["fast_risk_score"] = 99
# # # #     data["phishing"] = True

# # # #     with create_test_client() as client:
# # # #         response = client.post(
# # # #             "/api/v1/intake/events",
# # # #             json=data,
# # # #         )

# # # #     assert (
# # # #         response.status_code
# # # #         == 422
# # # #     )


# # # # def test_unknown_channel_is_rejected() -> None:
# # # #     data = deepcopy(
# # # #         MESSENGER_EVENT
# # # #     )

# # # #     data["channel"] = "telegram"

# # # #     with create_test_client() as client:
# # # #         response = client.post(
# # # #             "/api/v1/intake/events",
# # # #             json=data,
# # # #         )

# # # #     assert (
# # # #         response.status_code
# # # #         == 422
# # # #     )


# # # # def test_email_without_eml_is_rejected() -> None:
# # # #     data = deepcopy(
# # # #         EMAIL_EVENT
# # # #     )

# # # #     data["artifacts"] = []

# # # #     with create_test_client() as client:
# # # #         response = client.post(
# # # #             "/api/v1/intake/events",
# # # #             json=data,
# # # #         )

# # # #     assert (
# # # #         response.status_code
# # # #         == 422
# # # #     )


# # # # def test_naive_timestamp_is_rejected() -> None:
# # # #     data = deepcopy(
# # # #         EMAIL_EVENT
# # # #     )

# # # #     data["occurred_at"] = (
# # # #         "2026-09-12T12:30:00"
# # # #     )

# # # #     with create_test_client() as client:
# # # #         response = client.post(
# # # #             "/api/v1/intake/events",
# # # #             json=data,
# # # #         )

# # # #     assert (
# # # #         response.status_code
# # # #         == 422
# # # #     )


# # # # def test_unknown_field_is_rejected() -> None:
# # # #     data = deepcopy(
# # # #         EMAIL_EVENT
# # # #     )

# # # #     data["collector_decision"] = (
# # # #         "phishing"
# # # #     )

# # # #     with create_test_client() as client:
# # # #         response = client.post(
# # # #             "/api/v1/intake/events",
# # # #             json=data,
# # # #         )

# # # #     assert (
# # # #         response.status_code
# # # #         == 422
# # # #     )

# # # from __future__ import annotations

# # # from copy import deepcopy

# # # from fastapi import FastAPI
# # # from fastapi.testclient import (
# # #     TestClient,
# # # )
# # # from sqlalchemy import (
# # #     create_engine,
# # #     func,
# # #     select,
# # # )
# # # from sqlalchemy.orm import (
# # #     Session,
# # # )
# # # from sqlalchemy.pool import (
# # #     StaticPool,
# # # )

# # # from app.db.base import Base
# # # from app.db.models.security_event import (
# # #     SecurityEventRecord,
# # # )
# # # from app.db.session import (
# # #     get_db,
# # # )
# # # from app.intake.api import (
# # #     router,
# # # )


# # # test_engine = create_engine(
# # #     "sqlite+pysqlite:///:memory:",
# # #     connect_args={
# # #         "check_same_thread": False,
# # #     },
# # #     poolclass=StaticPool,
# # # )


# # # Base.metadata.create_all(
# # #     bind=test_engine
# # # )


# # # EMAIL_EVENT = {
# # #     "schema_version": "1.0",

# # #     "event_id": (
# # #         "11111111-1111-4111-"
# # #         "8111-111111111111"
# # #     ),

# # #     "channel": "email",

# # #     "source_system": (
# # #         "mail_collector_demo"
# # #     ),

# # #     "event_type": "message",

# # #     "occurred_at": (
# # #         "2026-09-12T12:30:00Z"
# # #     ),

# # #     "sender": {
# # #         "address": (
# # #             "sender@example.test"
# # #         ),
# # #         "is_external": True,
# # #     },

# # #     "recipients": [
# # #         {
# # #             "id": "employee-202",
# # #             "address": (
# # #                 "employee@company.test"
# # #             ),
# # #         }
# # #     ],

# # #     "context": {
# # #         "mailbox_id": "mailbox-12",
# # #     },

# # #     "payload": {
# # #         "format": "eml",
# # #     },

# # #     "artifacts": [
# # #         {
# # #             "artifact_id": (
# # #                 "22222222-2222-4222-"
# # #                 "8222-222222222222"
# # #             ),

# # #             "type": "eml",

# # #             "ref": (
# # #                 "collector://email/"
# # #                 "message-001.eml"
# # #             ),

# # #             "content_type": (
# # #                 "message/rfc822"
# # #             ),
# # #         }
# # #     ],
# # # }


# # # MESSENGER_EVENT = {
# # #     "schema_version": "1.0",

# # #     "event_id": (
# # #         "33333333-3333-4333-"
# # #         "8333-333333333333"
# # #     ),

# # #     "channel": (
# # #         "corporate_messenger"
# # #     ),

# # #     "source_system": (
# # #         "messenger_demo"
# # #     ),

# # #     "event_type": "message",

# # #     "occurred_at": (
# # #         "2026-09-12T12:35:00+03:00"
# # #     ),

# # #     "sender": {
# # #         "id": "employee-142",
# # #         "is_external": False,
# # #     },

# # #     "recipients": [
# # #         {
# # #             "id": "employee-088",
# # #         }
# # #     ],

# # #     "context": {
# # #         "conversation_id": "chat-44",
# # #         "previous_interaction_count": 27,
# # #         "days_since_last_interaction": 2,
# # #         "is_group_chat": False,
# # #     },

# # #     "payload": {
# # #         "format": "text",
# # #         "text": (
# # #             "Привет. Посмотри, пожалуйста, "
# # #             "документ перед встречей."
# # #         ),
# # #     },

# # #     "artifacts": [],
# # # }


# # # def override_get_db():
# # #     database = Session(
# # #         bind=test_engine
# # #     )

# # #     try:
# # #         yield database

# # #     finally:
# # #         database.close()


# # # def create_test_client() -> (
# # #     TestClient
# # # ):
# # #     test_app = FastAPI()

# # #     test_app.include_router(
# # #         router
# # #     )

# # #     test_app.dependency_overrides[
# # #         get_db
# # #     ] = override_get_db

# # #     return TestClient(
# # #         test_app
# # #     )


# # # def clear_security_events() -> None:
# # #     """
# # #     Изолирует тесты друг от друга,
# # #     поскольку StaticPool использует
# # #     одну in-memory SQLite-базу.
# # #     """

# # #     with Session(
# # #         bind=test_engine
# # #     ) as database:

# # #         database.query(
# # #             SecurityEventRecord
# # #         ).delete()

# # #         database.commit()


# # # def test_email_event_is_accepted_and_saved() -> None:
# # #     clear_security_events()

# # #     with create_test_client() as client:

# # #         response = client.post(
# # #             "/api/v1/intake/events",
# # #             json=EMAIL_EVENT,
# # #         )

# # #     assert (
# # #         response.status_code
# # #         == 202
# # #     )

# # #     assert response.json() == {
# # #         "accepted": True,

# # #         "event_id": (
# # #             "11111111-1111-4111-"
# # #             "8111-111111111111"
# # #         ),

# # #         "channel": "email",

# # #         "source_system": (
# # #             "mail_collector_demo"
# # #         ),

# # #         "processing_status": (
# # #             "accepted"
# # #         ),

# # #         "schema_version": "1.0",
# # #     }

# # #     with Session(
# # #         bind=test_engine
# # #     ) as database:

# # #         record = (
# # #             database.execute(
# # #                 select(
# # #                     SecurityEventRecord
# # #                 )
# # #                 .where(
# # #                     SecurityEventRecord
# # #                     .event_id
# # #                     == EMAIL_EVENT[
# # #                         "event_id"
# # #                     ]
# # #                 )
# # #             )
# # #             .scalars()
# # #             .first()
# # #         )

# # #         assert record is not None

# # #         assert (
# # #             record.channel
# # #             == "email"
# # #         )

# # #         assert (
# # #             record.processing_status
# # #             == "received"
# # #         )

# # #         assert (
# # #             record.routing_risk_score
# # #             is None
# # #         )

# # #         assert (
# # #             record.fast_risk_score
# # #             is None
# # #         )

# # #         assert (
# # #             record.primary_analysis_job_id
# # #             is None
# # #         )


# # # def test_messenger_event_is_accepted_and_saved() -> None:
# # #     clear_security_events()

# # #     with create_test_client() as client:

# # #         response = client.post(
# # #             "/api/v1/intake/events",
# # #             json=MESSENGER_EVENT,
# # #         )

# # #     assert (
# # #         response.status_code
# # #         == 202
# # #     )

# # #     data = response.json()

# # #     assert (
# # #         data["accepted"]
# # #         is True
# # #     )

# # #     assert (
# # #         data["channel"]
# # #         == "corporate_messenger"
# # #     )

# # #     with Session(
# # #         bind=test_engine
# # #     ) as database:

# # #         record = (
# # #             database.execute(
# # #                 select(
# # #                     SecurityEventRecord
# # #                 )
# # #                 .where(
# # #                     SecurityEventRecord
# # #                     .event_id
# # #                     == MESSENGER_EVENT[
# # #                         "event_id"
# # #                     ]
# # #                 )
# # #             )
# # #             .scalars()
# # #             .first()
# # #         )

# # #         assert record is not None

# # #         assert (
# # #             record.messenger_previous_interaction_count
# # #             == 27
# # #         )

# # #         assert (
# # #             record.messenger_days_since_last_interaction
# # #             == 2
# # #         )

# # #         assert (
# # #             record.routing_risk_score
# # #             is None
# # #         )

# # #         assert (
# # #             record.routing_reasons
# # #             == []
# # #         )


# # # def test_duplicate_event_is_idempotent() -> None:
# # #     """
# # #     Один event_id может быть
# # #     повторно доставлен Collector Module.

# # #     В БД должна остаться
# # #     ровно одна запись.
# # #     """

# # #     clear_security_events()

# # #     data = deepcopy(
# # #         MESSENGER_EVENT
# # #     )

# # #     data["event_id"] = (
# # #         "44444444-4444-4444-"
# # #         "8444-444444444444"
# # #     )

# # #     with create_test_client() as client:

# # #         first = client.post(
# # #             "/api/v1/intake/events",
# # #             json=data,
# # #         )

# # #         second = client.post(
# # #             "/api/v1/intake/events",
# # #             json=data,
# # #         )

# # #     assert (
# # #         first.status_code
# # #         == 202
# # #     )

# # #     assert (
# # #         second.status_code
# # #         == 202
# # #     )

# # #     assert (
# # #         first.json()
# # #         == second.json()
# # #     )

# # #     with Session(
# # #         bind=test_engine
# # #     ) as database:

# # #         count = database.scalar(
# # #             select(
# # #                 func.count()
# # #             )
# # #             .select_from(
# # #                 SecurityEventRecord
# # #             )
# # #             .where(
# # #                 SecurityEventRecord
# # #                 .event_id
# # #                 == data["event_id"]
# # #             )
# # #         )

# # #         assert count == 1


# # # def test_response_does_not_echo_payload() -> None:
# # #     clear_security_events()

# # #     with create_test_client() as client:

# # #         response = client.post(
# # #             "/api/v1/intake/events",
# # #             json=MESSENGER_EVENT,
# # #         )

# # #     assert (
# # #         response.status_code
# # #         == 202
# # #     )

# # #     data = response.json()

# # #     assert set(
# # #         data.keys()
# # #     ) == {
# # #         "accepted",
# # #         "event_id",
# # #         "channel",
# # #         "source_system",
# # #         "processing_status",
# # #         "schema_version",
# # #     }

# # #     assert (
# # #         "payload"
# # #         not in data
# # #     )

# # #     assert (
# # #         "sender"
# # #         not in data
# # #     )

# # #     assert (
# # #         "recipients"
# # #         not in data
# # #     )

# # #     assert (
# # #         "artifacts"
# # #         not in data
# # #     )


# # # def test_raw_messenger_text_is_not_saved() -> None:
# # #     clear_security_events()

# # #     data = deepcopy(
# # #         MESSENGER_EVENT
# # #     )

# # #     data["event_id"] = (
# # #         "55555555-5555-4555-"
# # #         "8555-555555555555"
# # #     )

# # #     data["payload"]["text"] = (
# # #         "Конфиденциальный тестовый текст."
# # #     )

# # #     with create_test_client() as client:

# # #         response = client.post(
# # #             "/api/v1/intake/events",
# # #             json=data,
# # #         )

# # #     assert (
# # #         response.status_code
# # #         == 202
# # #     )

# # #     with Session(
# # #         bind=test_engine
# # #     ) as database:

# # #         record = (
# # #             database.execute(
# # #                 select(
# # #                     SecurityEventRecord
# # #                 )
# # #                 .where(
# # #                     SecurityEventRecord
# # #                     .event_id
# # #                     == data["event_id"]
# # #                 )
# # #             )
# # #             .scalars()
# # #             .first()
# # #         )

# # #         assert record is not None

# # #         assert not hasattr(
# # #             record,
# # #             "text",
# # #         )

# # #         assert not hasattr(
# # #             record,
# # #             "payload",
# # #         )

# # #         assert not hasattr(
# # #             record,
# # #             "message_text",
# # #         )


# # # def test_collection_module_cannot_send_risk() -> None:
# # #     clear_security_events()

# # #     data = deepcopy(
# # #         MESSENGER_EVENT
# # #     )

# # #     data["routing_risk_score"] = 95
# # #     data["fast_risk_score"] = 99
# # #     data["phishing"] = True

# # #     with create_test_client() as client:

# # #         response = client.post(
# # #             "/api/v1/intake/events",
# # #             json=data,
# # #         )

# # #     assert (
# # #         response.status_code
# # #         == 422
# # #     )

# # #     with Session(
# # #         bind=test_engine
# # #     ) as database:

# # #         count = database.scalar(
# # #             select(
# # #                 func.count()
# # #             )
# # #             .select_from(
# # #                 SecurityEventRecord
# # #             )
# # #         )

# # #         assert count == 0


# # # def test_unknown_channel_is_rejected() -> None:
# # #     clear_security_events()

# # #     data = deepcopy(
# # #         MESSENGER_EVENT
# # #     )

# # #     data["channel"] = "telegram"

# # #     with create_test_client() as client:

# # #         response = client.post(
# # #             "/api/v1/intake/events",
# # #             json=data,
# # #         )

# # #     assert (
# # #         response.status_code
# # #         == 422
# # #     )


# # # def test_email_without_eml_is_rejected() -> None:
# # #     clear_security_events()

# # #     data = deepcopy(
# # #         EMAIL_EVENT
# # #     )

# # #     data["artifacts"] = []

# # #     with create_test_client() as client:

# # #         response = client.post(
# # #             "/api/v1/intake/events",
# # #             json=data,
# # #         )

# # #     assert (
# # #         response.status_code
# # #         == 422
# # #     )


# # # def test_naive_timestamp_is_rejected() -> None:
# # #     clear_security_events()

# # #     data = deepcopy(
# # #         EMAIL_EVENT
# # #     )

# # #     data["occurred_at"] = (
# # #         "2026-09-12T12:30:00"
# # #     )

# # #     with create_test_client() as client:

# # #         response = client.post(
# # #             "/api/v1/intake/events",
# # #             json=data,
# # #         )

# # #     assert (
# # #         response.status_code
# # #         == 422
# # #     )


# # # def test_unknown_field_is_rejected() -> None:
# # #     clear_security_events()

# # #     data = deepcopy(
# # #         EMAIL_EVENT
# # #     )

# # #     data["collector_decision"] = (
# # #         "phishing"
# # #     )

# # #     with create_test_client() as client:

# # #         response = client.post(
# # #             "/api/v1/intake/events",
# # #             json=data,
# # #         )

# # #     assert (
# # #         response.status_code
# # #         == 422
# # #     )



# # from __future__ import annotations

# # from copy import deepcopy

# # from fastapi import FastAPI
# # from fastapi.testclient import (
# #     TestClient,
# # )
# # from sqlalchemy import (
# #     create_engine,
# #     func,
# #     select,
# # )
# # from sqlalchemy.orm import (
# #     Session,
# # )
# # from sqlalchemy.pool import (
# #     StaticPool,
# # )

# # from app.db.base import Base
# # from app.db.models.analysis import (
# #     AnalysisJobRecord,
# # )
# # from app.db.models.security_event import (
# #     SecurityEventRecord,
# # )
# # from app.db.session import (
# #     get_db,
# # )
# # from app.intake.api import (
# #     router,
# # )


# # test_engine = create_engine(
# #     "sqlite+pysqlite:///:memory:",
# #     connect_args={
# #         "check_same_thread": False,
# #     },
# #     poolclass=StaticPool,
# # )


# # Base.metadata.create_all(
# #     bind=test_engine
# # )


# # EMAIL_EVENT = {
# #     "schema_version": "1.0",

# #     "event_id": (
# #         "11111111-1111-4111-"
# #         "8111-111111111111"
# #     ),

# #     "channel": "email",

# #     "source_system": (
# #         "mail_collector_demo"
# #     ),

# #     "event_type": "message",

# #     "occurred_at": (
# #         "2026-09-12T12:30:00Z"
# #     ),

# #     "sender": {
# #         "address": (
# #             "sender@example.test"
# #         ),
# #         "is_external": True,
# #     },

# #     "recipients": [
# #         {
# #             "id": "employee-202",
# #             "address": (
# #                 "employee@company.test"
# #             ),
# #         }
# #     ],

# #     "context": {
# #         "mailbox_id": "mailbox-12",
# #     },

# #     "payload": {
# #         "format": "eml",
# #     },

# #     "artifacts": [
# #         {
# #             "artifact_id": (
# #                 "22222222-2222-4222-"
# #                 "8222-222222222222"
# #             ),

# #             "type": "eml",

# #             "ref": (
# #                 "collector://email/"
# #                 "message-001.eml"
# #             ),

# #             "content_type": (
# #                 "message/rfc822"
# #             ),
# #         }
# #     ],
# # }


# # MESSENGER_EVENT = {
# #     "schema_version": "1.0",

# #     "event_id": (
# #         "33333333-3333-4333-"
# #         "8333-333333333333"
# #     ),

# #     "channel": (
# #         "corporate_messenger"
# #     ),

# #     "source_system": (
# #         "messenger_demo"
# #     ),

# #     "event_type": "message",

# #     "occurred_at": (
# #         "2026-09-12T12:35:00+03:00"
# #     ),

# #     "sender": {
# #         "id": "employee-142",
# #         "is_external": False,
# #     },

# #     "recipients": [
# #         {
# #             "id": "employee-088",
# #         }
# #     ],

# #     "context": {
# #         "conversation_id": "chat-44",
# #         "previous_interaction_count": 27,
# #         "days_since_last_interaction": 2,
# #         "is_group_chat": False,
# #     },

# #     "payload": {
# #         "format": "text",
# #         "text": (
# #             "Привет. Посмотри, пожалуйста, "
# #             "документ перед встречей."
# #         ),
# #     },

# #     "artifacts": [],
# # }


# # def override_get_db():
# #     database = Session(
# #         bind=test_engine
# #     )

# #     try:
# #         yield database

# #     finally:
# #         database.close()


# # def create_test_client() -> (
# #     TestClient
# # ):
# #     test_app = FastAPI()

# #     test_app.include_router(
# #         router
# #     )

# #     test_app.dependency_overrides[
# #         get_db
# #     ] = override_get_db

# #     return TestClient(
# #         test_app
# #     )


# # def clear_database() -> None:
# #     """
# #     Изолирует тесты друг от друга.
# #     """

# #     with Session(
# #         bind=test_engine
# #     ) as database:

# #         database.query(
# #             SecurityEventRecord
# #         ).delete()

# #         database.query(
# #             AnalysisJobRecord
# #         ).delete()

# #         database.commit()


# # def disable_email_background(
# #     monkeypatch,
# # ) -> list[dict]:
# #     """
# #     Подменяет реальный Email worker,
# #     чтобы API-тесты не запускали
# #     NLP/ML и не читали fixture-файл.

# #     Возвращает список вызовов worker.
# #     """

# #     calls: list[dict] = []

# #     def fake_worker(
# #         **kwargs,
# #     ) -> None:
# #         calls.append(
# #             kwargs
# #         )

# #     monkeypatch.setattr(
# #         (
# #             "app.intake.api."
# #             "run_automatic_email_analysis_job"
# #         ),
# #         fake_worker,
# #     )

# #     return calls


# # def test_email_event_is_accepted_and_job_is_created(
# #     monkeypatch,
# # ) -> None:
# #     clear_database()

# #     calls = disable_email_background(
# #         monkeypatch
# #     )

# #     with create_test_client() as client:

# #         response = client.post(
# #             "/api/v1/intake/events",
# #             json=EMAIL_EVENT,
# #         )

# #     assert (
# #         response.status_code
# #         == 202
# #     )

# #     assert response.json() == {
# #         "accepted": True,

# #         "event_id": (
# #             "11111111-1111-4111-"
# #             "8111-111111111111"
# #         ),

# #         "channel": "email",

# #         "source_system": (
# #             "mail_collector_demo"
# #         ),

# #         "processing_status": (
# #             "accepted"
# #         ),

# #         "schema_version": "1.0",
# #     }

# #     assert len(
# #         calls
# #     ) == 1

# #     with Session(
# #         bind=test_engine
# #     ) as database:

# #         record = (
# #             database.execute(
# #                 select(
# #                     SecurityEventRecord
# #                 )
# #                 .where(
# #                     SecurityEventRecord
# #                     .event_id
# #                     == EMAIL_EVENT[
# #                         "event_id"
# #                     ]
# #                 )
# #             )
# #             .scalars()
# #             .first()
# #         )

# #         assert record is not None

# #         assert (
# #             record.channel
# #             == "email"
# #         )

# #         assert (
# #             record.processing_status
# #             == "queued_fast"
# #         )

# #         assert (
# #             record.routing_status
# #             == "not_applicable"
# #         )

# #         assert (
# #             record.routing_risk_score
# #             is None
# #         )

# #         assert (
# #             record.primary_analysis_job_id
# #             is not None
# #         )

# #         job = database.get(
# #             AnalysisJobRecord,
# #             record.primary_analysis_job_id,
# #         )

# #         assert job is not None

# #         assert (
# #             job.analysis_type
# #             == "email"
# #         )

# #         assert (
# #             job.mode
# #             == "automatic"
# #         )

# #         assert (
# #             job.status
# #             == "queued"
# #         )


# # def test_messenger_event_is_only_registered(
# #     monkeypatch,
# # ) -> None:
# #     clear_database()

# #     calls = disable_email_background(
# #         monkeypatch
# #     )

# #     with create_test_client() as client:

# #         response = client.post(
# #             "/api/v1/intake/events",
# #             json=MESSENGER_EVENT,
# #         )

# #     assert (
# #         response.status_code
# #         == 202
# #     )

# #     assert calls == []

# #     with Session(
# #         bind=test_engine
# #     ) as database:

# #         record = (
# #             database.execute(
# #                 select(
# #                     SecurityEventRecord
# #                 )
# #                 .where(
# #                     SecurityEventRecord
# #                     .event_id
# #                     == MESSENGER_EVENT[
# #                         "event_id"
# #                     ]
# #                 )
# #             )
# #             .scalars()
# #             .first()
# #         )

# #         assert record is not None

# #         assert (
# #             record.processing_status
# #             == "received"
# #         )

# #         assert (
# #             record.routing_status
# #             == "not_evaluated"
# #         )

# #         assert (
# #             record.routing_risk_score
# #             is None
# #         )

# #         assert (
# #             record.primary_analysis_job_id
# #             is None
# #         )


# # def test_duplicate_email_does_not_create_second_job(
# #     monkeypatch,
# # ) -> None:
# #     clear_database()

# #     calls = disable_email_background(
# #         monkeypatch
# #     )

# #     data = deepcopy(
# #         EMAIL_EVENT
# #     )

# #     data["event_id"] = (
# #         "44444444-4444-4444-"
# #         "8444-444444444444"
# #     )

# #     with create_test_client() as client:

# #         first = client.post(
# #             "/api/v1/intake/events",
# #             json=data,
# #         )

# #         second = client.post(
# #             "/api/v1/intake/events",
# #             json=data,
# #         )

# #     assert (
# #         first.status_code
# #         == 202
# #     )

# #     assert (
# #         second.status_code
# #         == 202
# #     )

# #     assert len(
# #         calls
# #     ) == 1

# #     with Session(
# #         bind=test_engine
# #     ) as database:

# #         event_count = database.scalar(
# #             select(
# #                 func.count()
# #             )
# #             .select_from(
# #                 SecurityEventRecord
# #             )
# #             .where(
# #                 SecurityEventRecord
# #                 .event_id
# #                 == data["event_id"]
# #             )
# #         )

# #         job_count = database.scalar(
# #             select(
# #                 func.count()
# #             )
# #             .select_from(
# #                 AnalysisJobRecord
# #             )
# #         )

# #         assert event_count == 1

# #         assert job_count == 1


# # def test_duplicate_messenger_is_idempotent(
# #     monkeypatch,
# # ) -> None:
# #     clear_database()

# #     disable_email_background(
# #         monkeypatch
# #     )

# #     data = deepcopy(
# #         MESSENGER_EVENT
# #     )

# #     data["event_id"] = (
# #         "55555555-5555-4555-"
# #         "8555-555555555555"
# #     )

# #     with create_test_client() as client:

# #         first = client.post(
# #             "/api/v1/intake/events",
# #             json=data,
# #         )

# #         second = client.post(
# #             "/api/v1/intake/events",
# #             json=data,
# #         )

# #     assert (
# #         first.status_code
# #         == 202
# #     )

# #     assert (
# #         second.status_code
# #         == 202
# #     )

# #     with Session(
# #         bind=test_engine
# #     ) as database:

# #         event_count = database.scalar(
# #             select(
# #                 func.count()
# #             )
# #             .select_from(
# #                 SecurityEventRecord
# #             )
# #             .where(
# #                 SecurityEventRecord
# #                 .event_id
# #                 == data["event_id"]
# #             )
# #         )

# #         job_count = database.scalar(
# #             select(
# #                 func.count()
# #             )
# #             .select_from(
# #                 AnalysisJobRecord
# #             )
# #         )

# #         assert event_count == 1

# #         assert job_count == 0


# # def test_response_does_not_echo_payload(
# #     monkeypatch,
# # ) -> None:
# #     clear_database()

# #     disable_email_background(
# #         monkeypatch
# #     )

# #     with create_test_client() as client:

# #         response = client.post(
# #             "/api/v1/intake/events",
# #             json=MESSENGER_EVENT,
# #         )

# #     assert (
# #         response.status_code
# #         == 202
# #     )

# #     data = response.json()

# #     assert set(
# #         data.keys()
# #     ) == {
# #         "accepted",
# #         "event_id",
# #         "channel",
# #         "source_system",
# #         "processing_status",
# #         "schema_version",
# #     }

# #     assert (
# #         "payload"
# #         not in data
# #     )

# #     assert (
# #         "sender"
# #         not in data
# #     )

# #     assert (
# #         "recipients"
# #         not in data
# #     )

# #     assert (
# #         "artifacts"
# #         not in data
# #     )


# # def test_collection_module_cannot_send_risk(
# #     monkeypatch,
# # ) -> None:
# #     clear_database()

# #     disable_email_background(
# #         monkeypatch
# #     )

# #     data = deepcopy(
# #         MESSENGER_EVENT
# #     )

# #     data["routing_risk_score"] = 95
# #     data["fast_risk_score"] = 99
# #     data["phishing"] = True

# #     with create_test_client() as client:

# #         response = client.post(
# #             "/api/v1/intake/events",
# #             json=data,
# #         )

# #     assert (
# #         response.status_code
# #         == 422
# #     )

# #     with Session(
# #         bind=test_engine
# #     ) as database:

# #         event_count = database.scalar(
# #             select(
# #                 func.count()
# #             )
# #             .select_from(
# #                 SecurityEventRecord
# #             )
# #         )

# #         job_count = database.scalar(
# #             select(
# #                 func.count()
# #             )
# #             .select_from(
# #                 AnalysisJobRecord
# #             )
# #         )

# #         assert event_count == 0

# #         assert job_count == 0


# # def test_unknown_channel_is_rejected(
# #     monkeypatch,
# # ) -> None:
# #     clear_database()

# #     disable_email_background(
# #         monkeypatch
# #     )

# #     data = deepcopy(
# #         MESSENGER_EVENT
# #     )

# #     data["channel"] = "telegram"

# #     with create_test_client() as client:

# #         response = client.post(
# #             "/api/v1/intake/events",
# #             json=data,
# #         )

# #     assert (
# #         response.status_code
# #         == 422
# #     )


# # def test_email_without_eml_is_rejected(
# #     monkeypatch,
# # ) -> None:
# #     clear_database()

# #     disable_email_background(
# #         monkeypatch
# #     )

# #     data = deepcopy(
# #         EMAIL_EVENT
# #     )

# #     data["artifacts"] = []

# #     with create_test_client() as client:

# #         response = client.post(
# #             "/api/v1/intake/events",
# #             json=data,
# #         )

# #     assert (
# #         response.status_code
# #         == 422
# #     )


# # def test_naive_timestamp_is_rejected(
# #     monkeypatch,
# # ) -> None:
# #     clear_database()

# #     disable_email_background(
# #         monkeypatch
# #     )

# #     data = deepcopy(
# #         EMAIL_EVENT
# #     )

# #     data["occurred_at"] = (
# #         "2026-09-12T12:30:00"
# #     )

# #     with create_test_client() as client:

# #         response = client.post(
# #             "/api/v1/intake/events",
# #             json=data,
# #         )

# #     assert (
# #         response.status_code
# #         == 422
# #     )


# # def test_unknown_field_is_rejected(
# #     monkeypatch,
# # ) -> None:
# #     clear_database()

# #     disable_email_background(
# #         monkeypatch
# #     )

# #     data = deepcopy(
# #         EMAIL_EVENT
# #     )

# #     data["collector_decision"] = (
# #         "phishing"
# #     )

# #     with create_test_client() as client:

# #         response = client.post(
# #             "/api/v1/intake/events",
# #             json=data,
# #         )

# #     assert (
# #         response.status_code
# #         == 422
# #     )

# from __future__ import annotations

# from copy import deepcopy

# from fastapi import FastAPI
# from fastapi.testclient import (
#     TestClient,
# )
# from sqlalchemy import (
#     create_engine,
#     func,
#     select,
# )
# from sqlalchemy.orm import (
#     Session,
# )
# from sqlalchemy.pool import (
#     StaticPool,
# )

# from app.db.base import Base
# from app.db.models.analysis import (
#     AnalysisJobRecord,
# )
# from app.db.models.security_event import (
#     SecurityEventRecord,
# )
# from app.db.session import (
#     get_db,
# )
# from app.intake.api import (
#     router,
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
#         "11111111-1111-4111-"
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
#                 "22222222-2222-4222-"
#                 "8222-222222222222"
#             ),

#             "type": "eml",

#             "ref": (
#                 "collector://email/"
#                 "message-001.eml"
#             ),

#             "content_type": (
#                 "message/rfc822"
#             ),
#         }
#     ],
# }


# MESSENGER_EVENT = {
#     "schema_version": "1.0",

#     "event_id": (
#         "33333333-3333-4333-"
#         "8333-333333333333"
#     ),

#     "channel": (
#         "corporate_messenger"
#     ),

#     "source_system": (
#         "messenger_demo"
#     ),

#     "event_type": "message",

#     "occurred_at": (
#         "2026-09-12T12:35:00+03:00"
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
#         "conversation_id": "chat-44",
#         "previous_interaction_count": 84,
#         "days_since_last_interaction": 1,
#         "is_group_chat": False,
#     },

#     "payload": {
#         "format": "text",
#         "text": (
#             "Привет. Совещание "
#             "перенесли на 16:00."
#         ),
#     },

#     "artifacts": [],
# }


# def override_get_db():
#     database = Session(
#         bind=test_engine
#     )

#     try:
#         yield database

#     finally:
#         database.close()


# def create_test_client() -> (
#     TestClient
# ):
#     test_app = FastAPI()

#     test_app.include_router(
#         router
#     )

#     test_app.dependency_overrides[
#         get_db
#     ] = override_get_db

#     return TestClient(
#         test_app
#     )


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


# def disable_email_background(
#     monkeypatch,
# ) -> list[dict]:
#     """
#     Не запускаем настоящую
#     NLP/ML Email-проверку
#     в API unit tests.
#     """

#     calls: list[dict] = []

#     def fake_worker(
#         **kwargs,
#     ) -> None:
#         calls.append(
#             kwargs
#         )

#     monkeypatch.setattr(
#         (
#             "app.intake.api."
#             "run_automatic_email_analysis_job"
#         ),
#         fake_worker,
#     )

#     return calls


# def test_email_event_is_accepted_and_job_is_created(
#     monkeypatch,
# ) -> None:
#     clear_database()

#     calls = disable_email_background(
#         monkeypatch
#     )

#     with create_test_client() as client:

#         response = client.post(
#             "/api/v1/intake/events",
#             json=EMAIL_EVENT,
#         )

#     assert (
#         response.status_code
#         == 202
#     )

#     assert len(
#         calls
#     ) == 1

#     with Session(
#         bind=test_engine
#     ) as database:

#         record = (
#             database.execute(
#                 select(
#                     SecurityEventRecord
#                 )
#                 .where(
#                     SecurityEventRecord
#                     .event_id
#                     == EMAIL_EVENT[
#                         "event_id"
#                     ]
#                 )
#             )
#             .scalars()
#             .first()
#         )

#         assert record is not None

#         assert (
#             record.processing_status
#             == "queued_fast"
#         )

#         assert (
#             record.routing_status
#             == "not_applicable"
#         )

#         assert (
#             record.routing_risk_score
#             is None
#         )

#         assert (
#             record.primary_analysis_job_id
#             is not None
#         )


# def test_normal_messenger_is_routed_and_filtered(
#     monkeypatch,
# ) -> None:
#     clear_database()

#     calls = disable_email_background(
#         monkeypatch
#     )

#     with create_test_client() as client:

#         response = client.post(
#             "/api/v1/intake/events",
#             json=MESSENGER_EVENT,
#         )

#     assert (
#         response.status_code
#         == 202
#     )

#     assert calls == []

#     with Session(
#         bind=test_engine
#     ) as database:

#         record = (
#             database.execute(
#                 select(
#                     SecurityEventRecord
#                 )
#                 .where(
#                     SecurityEventRecord
#                     .event_id
#                     == MESSENGER_EVENT[
#                         "event_id"
#                     ]
#                 )
#             )
#             .scalars()
#             .first()
#         )

#         assert record is not None

#         assert (
#             record.processing_status
#             == "routed"
#         )

#         assert (
#             record.routing_status
#             == "filtered"
#         )

#         assert (
#             record.routing_risk_score
#             == 0
#         )

#         assert (
#             record.routing_reasons
#             == []
#         )

#         assert (
#             record.primary_analysis_job_id
#             is None
#         )


# def test_first_contact_requires_full_analysis(
#     monkeypatch,
# ) -> None:
#     clear_database()

#     disable_email_background(
#         monkeypatch
#     )

#     data = deepcopy(
#         MESSENGER_EVENT
#     )

#     data["event_id"] = (
#         "44444444-4444-4444-"
#         "8444-444444444444"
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

#     with create_test_client() as client:

#         response = client.post(
#             "/api/v1/intake/events",
#             json=data,
#         )

#     assert (
#         response.status_code
#         == 202
#     )

#     with Session(
#         bind=test_engine
#     ) as database:

#         record = (
#             database.execute(
#                 select(
#                     SecurityEventRecord
#                 )
#                 .where(
#                     SecurityEventRecord
#                     .event_id
#                     == data["event_id"]
#                 )
#             )
#             .scalars()
#             .first()
#         )

#         assert record is not None

#         assert (
#             record.processing_status
#             == "routed"
#         )

#         assert (
#             record.routing_status
#             == "analysis_required"
#         )

#         assert (
#             record.routing_risk_score
#             == 30
#         )

#         codes = {
#             item["code"]
#             for item
#             in record.routing_reasons
#         }

#         assert (
#             "first_contact"
#             in codes
#         )


# def test_compromised_known_colleague_requires_analysis(
#     monkeypatch,
# ) -> None:
#     clear_database()

#     disable_email_background(
#         monkeypatch
#     )

#     data = deepcopy(
#         MESSENGER_EVENT
#     )

#     data["event_id"] = (
#         "55555555-5555-4555-"
#         "8555-555555555555"
#     )

#     data["context"][
#         "previous_interaction_count"
#     ] = 84

#     data["context"][
#         "days_since_last_interaction"
#     ] = 1

#     data["payload"]["text"] = (
#         "Срочно перейди по ссылке "
#         "https://account-check.example.test/login "
#         "и подтверди пароль, иначе "
#         "доступ сегодня заблокируют."
#     )

#     with create_test_client() as client:

#         response = client.post(
#             "/api/v1/intake/events",
#             json=data,
#         )

#     assert (
#         response.status_code
#         == 202
#     )

#     with Session(
#         bind=test_engine
#     ) as database:

#         record = (
#             database.execute(
#                 select(
#                     SecurityEventRecord
#                 )
#                 .where(
#                     SecurityEventRecord
#                     .event_id
#                     == data["event_id"]
#                 )
#             )
#             .scalars()
#             .first()
#         )

#         assert record is not None

#         assert (
#             record.routing_status
#             == "analysis_required"
#         )

#         assert (
#             record.routing_risk_score
#             == 75
#         )

#         codes = {
#             item["code"]
#             for item
#             in record.routing_reasons
#         }

#         assert {
#             "contains_url",
#             "credential_request",
#             "urgency_or_threat",
#         }.issubset(
#             codes
#         )

#         assert (
#             "known_contact_safe"
#             not in codes
#         )


# def test_duplicate_email_does_not_create_second_job(
#     monkeypatch,
# ) -> None:
#     clear_database()

#     calls = disable_email_background(
#         monkeypatch
#     )

#     data = deepcopy(
#         EMAIL_EVENT
#     )

#     data["event_id"] = (
#         "66666666-6666-4666-"
#         "8666-666666666666"
#     )

#     with create_test_client() as client:

#         first = client.post(
#             "/api/v1/intake/events",
#             json=data,
#         )

#         second = client.post(
#             "/api/v1/intake/events",
#             json=data,
#         )

#     assert (
#         first.status_code
#         == 202
#     )

#     assert (
#         second.status_code
#         == 202
#     )

#     assert len(
#         calls
#     ) == 1

#     with Session(
#         bind=test_engine
#     ) as database:

#         event_count = database.scalar(
#             select(
#                 func.count()
#             )
#             .select_from(
#                 SecurityEventRecord
#             )
#             .where(
#                 SecurityEventRecord
#                 .event_id
#                 == data["event_id"]
#             )
#         )

#         job_count = database.scalar(
#             select(
#                 func.count()
#             )
#             .select_from(
#                 AnalysisJobRecord
#             )
#         )

#         assert event_count == 1
#         assert job_count == 1


# def test_duplicate_messenger_keeps_same_routing(
#     monkeypatch,
# ) -> None:
#     clear_database()

#     disable_email_background(
#         monkeypatch
#     )

#     data = deepcopy(
#         MESSENGER_EVENT
#     )

#     data["event_id"] = (
#         "77777777-7777-4777-"
#         "8777-777777777777"
#     )

#     data["context"][
#         "previous_interaction_count"
#     ] = 0

#     with create_test_client() as client:

#         first = client.post(
#             "/api/v1/intake/events",
#             json=data,
#         )

#         second = client.post(
#             "/api/v1/intake/events",
#             json=data,
#         )

#     assert (
#         first.status_code
#         == 202
#     )

#     assert (
#         second.status_code
#         == 202
#     )

#     with Session(
#         bind=test_engine
#     ) as database:

#         event_count = database.scalar(
#             select(
#                 func.count()
#             )
#             .select_from(
#                 SecurityEventRecord
#             )
#             .where(
#                 SecurityEventRecord
#                 .event_id
#                 == data["event_id"]
#             )
#         )

#         job_count = database.scalar(
#             select(
#                 func.count()
#             )
#             .select_from(
#                 AnalysisJobRecord
#             )
#         )

#         record = (
#             database.execute(
#                 select(
#                     SecurityEventRecord
#                 )
#                 .where(
#                     SecurityEventRecord
#                     .event_id
#                     == data["event_id"]
#                 )
#             )
#             .scalars()
#             .first()
#         )

#         assert event_count == 1
#         assert job_count == 0

#         assert record is not None

#         assert (
#             record.routing_risk_score
#             == 30
#         )

#         assert (
#             record.routing_status
#             == "analysis_required"
#         )


# def test_response_does_not_echo_payload(
#     monkeypatch,
# ) -> None:
#     clear_database()

#     disable_email_background(
#         monkeypatch
#     )

#     with create_test_client() as client:

#         response = client.post(
#             "/api/v1/intake/events",
#             json=MESSENGER_EVENT,
#         )

#     assert (
#         response.status_code
#         == 202
#     )

#     data = response.json()

#     assert set(
#         data.keys()
#     ) == {
#         "accepted",
#         "event_id",
#         "channel",
#         "source_system",
#         "processing_status",
#         "schema_version",
#     }

#     assert (
#         "payload"
#         not in data
#     )

#     assert (
#         "sender"
#         not in data
#     )

#     assert (
#         "recipients"
#         not in data
#     )

#     assert (
#         "artifacts"
#         not in data
#     )


# def test_collection_module_cannot_send_risk(
#     monkeypatch,
# ) -> None:
#     clear_database()

#     disable_email_background(
#         monkeypatch
#     )

#     data = deepcopy(
#         MESSENGER_EVENT
#     )

#     data["routing_risk_score"] = 95
#     data["fast_risk_score"] = 99
#     data["phishing"] = True

#     with create_test_client() as client:

#         response = client.post(
#             "/api/v1/intake/events",
#             json=data,
#         )

#     assert (
#         response.status_code
#         == 422
#     )

#     with Session(
#         bind=test_engine
#     ) as database:

#         event_count = database.scalar(
#             select(
#                 func.count()
#             )
#             .select_from(
#                 SecurityEventRecord
#             )
#         )

#         job_count = database.scalar(
#             select(
#                 func.count()
#             )
#             .select_from(
#                 AnalysisJobRecord
#             )
#         )

#         assert event_count == 0
#         assert job_count == 0


# def test_unknown_channel_is_rejected(
#     monkeypatch,
# ) -> None:
#     clear_database()

#     disable_email_background(
#         monkeypatch
#     )

#     data = deepcopy(
#         MESSENGER_EVENT
#     )

#     data["channel"] = "telegram"

#     with create_test_client() as client:

#         response = client.post(
#             "/api/v1/intake/events",
#             json=data,
#         )

#     assert (
#         response.status_code
#         == 422
#     )


# def test_email_without_eml_is_rejected(
#     monkeypatch,
# ) -> None:
#     clear_database()

#     disable_email_background(
#         monkeypatch
#     )

#     data = deepcopy(
#         EMAIL_EVENT
#     )

#     data["artifacts"] = []

#     with create_test_client() as client:

#         response = client.post(
#             "/api/v1/intake/events",
#             json=data,
#         )

#     assert (
#         response.status_code
#         == 422
#     )


# def test_naive_timestamp_is_rejected(
#     monkeypatch,
# ) -> None:
#     clear_database()

#     disable_email_background(
#         monkeypatch
#     )

#     data = deepcopy(
#         EMAIL_EVENT
#     )

#     data["occurred_at"] = (
#         "2026-09-12T12:30:00"
#     )

#     with create_test_client() as client:

#         response = client.post(
#             "/api/v1/intake/events",
#             json=data,
#         )

#     assert (
#         response.status_code
#         == 422
#     )


# def test_unknown_field_is_rejected(
#     monkeypatch,
# ) -> None:
#     clear_database()

#     disable_email_background(
#         monkeypatch
#     )

#     data = deepcopy(
#         EMAIL_EVENT
#     )

#     data["collector_decision"] = (
#         "phishing"
#     )

#     with create_test_client() as client:

#         response = client.post(
#             "/api/v1/intake/events",
#             json=data,
#         )

#     assert (
#         response.status_code
#         == 422
#     )

from __future__ import annotations

from copy import deepcopy

from fastapi import FastAPI
from fastapi.testclient import (
    TestClient,
)
from sqlalchemy import (
    create_engine,
    func,
    select,
)
from sqlalchemy.orm import (
    Session,
)
from sqlalchemy.pool import (
    StaticPool,
)

from app.db.base import Base
from app.db.models.analysis import (
    AnalysisJobRecord,
)
from app.db.models.security_event import (
    SecurityEventRecord,
)
from app.db.session import (
    get_db,
)
from app.intake.api import (
    router,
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
        "11111111-1111-4111-"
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
                "22222222-2222-4222-"
                "8222-222222222222"
            ),

            "type": "eml",

            "ref": (
                "collector://email/"
                "message-001.eml"
            ),

            "content_type": (
                "message/rfc822"
            ),
        }
    ],
}


MESSENGER_EVENT = {
    "schema_version": "1.0",

    "event_id": (
        "33333333-3333-4333-"
        "8333-333333333333"
    ),

    "channel": (
        "corporate_messenger"
    ),

    "source_system": (
        "messenger_demo"
    ),

    "event_type": "message",

    "occurred_at": (
        "2026-09-12T12:35:00+03:00"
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
        "conversation_id": "chat-44",
        "previous_interaction_count": 84,
        "days_since_last_interaction": 1,
        "is_group_chat": False,
    },

    "payload": {
        "format": "text",
        "text": (
            "Привет. Совещание "
            "перенесли на 16:00."
        ),
    },

    "artifacts": [],
}


def override_get_db():
    database = Session(
        bind=test_engine
    )

    try:
        yield database

    finally:
        database.close()


def create_test_client() -> (
    TestClient
):
    test_app = FastAPI()

    test_app.include_router(
        router
    )

    test_app.dependency_overrides[
        get_db
    ] = override_get_db

    return TestClient(
        test_app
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


def disable_background_workers(
    monkeypatch,
) -> tuple[
    list[dict],
    list[dict],
]:
    """
    API unit tests не должны
    реально запускать тяжёлые
    Email / mDeBERTa analyses.
    """

    email_calls: list[dict] = []
    messenger_calls: list[dict] = []

    def fake_email_worker(
        **kwargs,
    ) -> None:
        email_calls.append(
            kwargs
        )

    def fake_messenger_worker(
        **kwargs,
    ) -> None:
        messenger_calls.append(
            kwargs
        )

    monkeypatch.setattr(
        (
            "app.intake.api."
            "run_automatic_email_analysis_job"
        ),
        fake_email_worker,
    )

    monkeypatch.setattr(
        (
            "app.intake.api."
            "run_automatic_messenger_analysis_job"
        ),
        fake_messenger_worker,
    )

    return (
        email_calls,
        messenger_calls,
    )


def test_email_event_is_accepted_and_job_is_created(
    monkeypatch,
) -> None:
    clear_database()

    (
        email_calls,
        messenger_calls,
    ) = disable_background_workers(
        monkeypatch
    )

    with create_test_client() as client:

        response = client.post(
            "/api/v1/intake/events",
            json=EMAIL_EVENT,
        )

    assert (
        response.status_code
        == 202
    )

    assert len(
        email_calls
    ) == 1

    assert (
        messenger_calls
        == []
    )

    with Session(
        bind=test_engine
    ) as database:

        record = (
            database.execute(
                select(
                    SecurityEventRecord
                )
                .where(
                    SecurityEventRecord
                    .event_id
                    == EMAIL_EVENT[
                        "event_id"
                    ]
                )
            )
            .scalars()
            .first()
        )

        assert record is not None

        assert (
            record.processing_status
            == "queued_fast"
        )

        assert (
            record.routing_status
            == "not_applicable"
        )

        assert (
            record.routing_risk_score
            is None
        )

        assert (
            record.primary_analysis_job_id
            is not None
        )


def test_normal_messenger_is_filtered_without_job(
    monkeypatch,
) -> None:
    clear_database()

    (
        email_calls,
        messenger_calls,
    ) = disable_background_workers(
        monkeypatch
    )

    with create_test_client() as client:

        response = client.post(
            "/api/v1/intake/events",
            json=MESSENGER_EVENT,
        )

    assert (
        response.status_code
        == 202
    )

    assert email_calls == []
    assert messenger_calls == []

    with Session(
        bind=test_engine
    ) as database:

        record = (
            database.execute(
                select(
                    SecurityEventRecord
                )
                .where(
                    SecurityEventRecord
                    .event_id
                    == MESSENGER_EVENT[
                        "event_id"
                    ]
                )
            )
            .scalars()
            .first()
        )

        assert record is not None

        assert (
            record.processing_status
            == "routed"
        )

        assert (
            record.routing_status
            == "filtered"
        )

        assert (
            record.routing_risk_score
            == 0
        )

        assert (
            record.primary_analysis_job_id
            is None
        )


def test_first_contact_creates_automatic_text_job(
    monkeypatch,
) -> None:
    clear_database()

    (
        email_calls,
        messenger_calls,
    ) = disable_background_workers(
        monkeypatch
    )

    data = deepcopy(
        MESSENGER_EVENT
    )

    data["event_id"] = (
        "44444444-4444-4444-"
        "8444-444444444444"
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

    with create_test_client() as client:

        response = client.post(
            "/api/v1/intake/events",
            json=data,
        )

    assert (
        response.status_code
        == 202
    )

    assert email_calls == []

    assert len(
        messenger_calls
    ) == 1

    with Session(
        bind=test_engine
    ) as database:

        record = (
            database.execute(
                select(
                    SecurityEventRecord
                )
                .where(
                    SecurityEventRecord
                    .event_id
                    == data["event_id"]
                )
            )
            .scalars()
            .first()
        )

        assert record is not None

        assert (
            record.routing_status
            == "analysis_required"
        )

        assert (
            record.routing_risk_score
            == 30
        )

        # После Routing событие уже
        # поставлено в Fast analysis.
        assert (
            record.processing_status
            == "queued_fast"
        )

        assert (
            record.primary_analysis_job_id
            is not None
        )

        job = database.get(
            AnalysisJobRecord,
            record.primary_analysis_job_id,
        )

        assert job is not None

        assert (
            job.analysis_type
            == "text"
        )

        assert (
            job.mode
            == "automatic"
        )


def test_compromised_known_colleague_creates_text_job(
    monkeypatch,
) -> None:
    clear_database()

    (
        email_calls,
        messenger_calls,
    ) = disable_background_workers(
        monkeypatch
    )

    data = deepcopy(
        MESSENGER_EVENT
    )

    data["event_id"] = (
        "55555555-5555-4555-"
        "8555-555555555555"
    )

    data["payload"]["text"] = (
        "Срочно перейди по ссылке "
        "https://account-check.example.test/login "
        "и подтверди пароль, иначе "
        "доступ сегодня заблокируют."
    )

    with create_test_client() as client:

        response = client.post(
            "/api/v1/intake/events",
            json=data,
        )

    assert (
        response.status_code
        == 202
    )

    assert email_calls == []

    assert len(
        messenger_calls
    ) == 1

    with Session(
        bind=test_engine
    ) as database:

        record = (
            database.execute(
                select(
                    SecurityEventRecord
                )
                .where(
                    SecurityEventRecord
                    .event_id
                    == data["event_id"]
                )
            )
            .scalars()
            .first()
        )

        assert record is not None

        assert (
            record.routing_status
            == "analysis_required"
        )

        assert (
            record.routing_risk_score
            == 75
        )

        assert (
            record.processing_status
            == "queued_fast"
        )

        assert (
            record.primary_analysis_job_id
            is not None
        )

        codes = {
            item["code"]
            for item
            in record.routing_reasons
        }

        assert {
            "contains_url",
            "credential_request",
            "urgency_or_threat",
        }.issubset(
            codes
        )


def test_duplicate_email_does_not_create_second_job(
    monkeypatch,
) -> None:
    clear_database()

    (
        email_calls,
        messenger_calls,
    ) = disable_background_workers(
        monkeypatch
    )

    data = deepcopy(
        EMAIL_EVENT
    )

    data["event_id"] = (
        "66666666-6666-4666-"
        "8666-666666666666"
    )

    with create_test_client() as client:

        first = client.post(
            "/api/v1/intake/events",
            json=data,
        )

        second = client.post(
            "/api/v1/intake/events",
            json=data,
        )

    assert (
        first.status_code
        == 202
    )

    assert (
        second.status_code
        == 202
    )

    assert len(
        email_calls
    ) == 1

    assert (
        messenger_calls
        == []
    )

    with Session(
        bind=test_engine
    ) as database:

        event_count = database.scalar(
            select(
                func.count()
            )
            .select_from(
                SecurityEventRecord
            )
            .where(
                SecurityEventRecord
                .event_id
                == data["event_id"]
            )
        )

        job_count = database.scalar(
            select(
                func.count()
            )
            .select_from(
                AnalysisJobRecord
            )
        )

        assert event_count == 1
        assert job_count == 1


def test_duplicate_messenger_does_not_create_second_job(
    monkeypatch,
) -> None:
    clear_database()

    (
        email_calls,
        messenger_calls,
    ) = disable_background_workers(
        monkeypatch
    )

    data = deepcopy(
        MESSENGER_EVENT
    )

    data["event_id"] = (
        "77777777-7777-4777-"
        "8777-777777777777"
    )

    data["context"][
        "previous_interaction_count"
    ] = 0

    data["context"][
        "days_since_last_interaction"
    ] = None

    with create_test_client() as client:

        first = client.post(
            "/api/v1/intake/events",
            json=data,
        )

        second = client.post(
            "/api/v1/intake/events",
            json=data,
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
        email_calls
        == []
    )

    assert len(
        messenger_calls
    ) == 1

    with Session(
        bind=test_engine
    ) as database:

        event_count = database.scalar(
            select(
                func.count()
            )
            .select_from(
                SecurityEventRecord
            )
            .where(
                SecurityEventRecord
                .event_id
                == data["event_id"]
            )
        )

        job_count = database.scalar(
            select(
                func.count()
            )
            .select_from(
                AnalysisJobRecord
            )
        )

        record = (
            database.execute(
                select(
                    SecurityEventRecord
                )
                .where(
                    SecurityEventRecord
                    .event_id
                    == data["event_id"]
                )
            )
            .scalars()
            .first()
        )

        assert event_count == 1
        assert job_count == 1

        assert record is not None

        assert (
            record.routing_risk_score
            == 30
        )

        assert (
            record.routing_status
            == "analysis_required"
        )


def test_response_does_not_echo_payload(
    monkeypatch,
) -> None:
    clear_database()

    disable_background_workers(
        monkeypatch
    )

    with create_test_client() as client:

        response = client.post(
            "/api/v1/intake/events",
            json=MESSENGER_EVENT,
        )

    assert (
        response.status_code
        == 202
    )

    data = response.json()

    assert set(
        data.keys()
    ) == {
        "accepted",
        "event_id",
        "channel",
        "source_system",
        "processing_status",
        "schema_version",
    }

    assert (
        "payload"
        not in data
    )

    assert (
        "sender"
        not in data
    )

    assert (
        "recipients"
        not in data
    )

    assert (
        "artifacts"
        not in data
    )


def test_collection_module_cannot_send_risk(
    monkeypatch,
) -> None:
    clear_database()

    disable_background_workers(
        monkeypatch
    )

    data = deepcopy(
        MESSENGER_EVENT
    )

    data["routing_risk_score"] = 95
    data["fast_risk_score"] = 99
    data["phishing"] = True

    with create_test_client() as client:

        response = client.post(
            "/api/v1/intake/events",
            json=data,
        )

    assert (
        response.status_code
        == 422
    )

    with Session(
        bind=test_engine
    ) as database:

        event_count = database.scalar(
            select(
                func.count()
            )
            .select_from(
                SecurityEventRecord
            )
        )

        job_count = database.scalar(
            select(
                func.count()
            )
            .select_from(
                AnalysisJobRecord
            )
        )

        assert event_count == 0
        assert job_count == 0


def test_unknown_channel_is_rejected(
    monkeypatch,
) -> None:
    clear_database()

    disable_background_workers(
        monkeypatch
    )

    data = deepcopy(
        MESSENGER_EVENT
    )

    data["channel"] = "telegram"

    with create_test_client() as client:

        response = client.post(
            "/api/v1/intake/events",
            json=data,
        )

    assert (
        response.status_code
        == 422
    )


def test_email_without_eml_is_rejected(
    monkeypatch,
) -> None:
    clear_database()

    disable_background_workers(
        monkeypatch
    )

    data = deepcopy(
        EMAIL_EVENT
    )

    data["artifacts"] = []

    with create_test_client() as client:

        response = client.post(
            "/api/v1/intake/events",
            json=data,
        )

    assert (
        response.status_code
        == 422
    )


def test_naive_timestamp_is_rejected(
    monkeypatch,
) -> None:
    clear_database()

    disable_background_workers(
        monkeypatch
    )

    data = deepcopy(
        EMAIL_EVENT
    )

    data["occurred_at"] = (
        "2026-09-12T12:30:00"
    )

    with create_test_client() as client:

        response = client.post(
            "/api/v1/intake/events",
            json=data,
        )

    assert (
        response.status_code
        == 422
    )


def test_unknown_field_is_rejected(
    monkeypatch,
) -> None:
    clear_database()

    disable_background_workers(
        monkeypatch
    )

    data = deepcopy(
        EMAIL_EVENT
    )

    data["collector_decision"] = (
        "phishing"
    )

    with create_test_client() as client:

        response = client.post(
            "/api/v1/intake/events",
            json=data,
        )

    assert (
        response.status_code
        == 422
    )