# from __future__ import annotations

# from datetime import (
#     datetime,
#     timezone,
# )

# from fastapi import FastAPI
# from fastapi.staticfiles import (
#     StaticFiles,
# )
# from fastapi.testclient import (
#     TestClient,
# )
# from sqlalchemy import (
#     create_engine,
# )
# from sqlalchemy.orm import Session
# from sqlalchemy.pool import StaticPool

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
# from app.web.security_routes import (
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


# def override_get_db():

#     database = Session(
#         bind=test_engine
#     )

#     try:
#         yield database

#     finally:
#         database.close()


# def create_test_client() -> TestClient:

#     test_app = FastAPI()

#     test_app.mount(
#         "/static",
#         StaticFiles(
#             directory="app/static"
#         ),
#         name="static",
#     )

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


# def seed_security_events() -> None:

#     now = datetime(
#         2026,
#         9,
#         13,
#         12,
#         0,
#         tzinfo=timezone.utc,
#     )

#     email = SecurityEventRecord(
#         event_id=(
#             "11111111-1111-4111-"
#             "8111-111111111111"
#         ),

#         schema_version="1.0",

#         channel="email",

#         source_system=(
#             "mail_collector_demo"
#         ),

#         event_type="message",

#         occurred_at=now,

#         sender_is_external=True,

#         recipient_count=1,

#         artifact_count=1,

#         processing_status=(
#             "fast_completed"
#         ),

#         routing_status=(
#             "not_applicable"
#         ),

#         routing_risk_score=None,

#         routing_reasons=[],

#         fast_risk_score=80,

#         fast_risk_level="high",

#         deep_triggered=False,

#         deep_trigger_reasons=[],

#         decision=None,

#         decision_reasons=[],
#     )

#     messenger = SecurityEventRecord(
#         event_id=(
#             "22222222-2222-4222-"
#             "8222-222222222222"
#         ),

#         schema_version="1.0",

#         channel=(
#             "corporate_messenger"
#         ),

#         source_system=(
#             "messenger_demo"
#         ),

#         event_type="message",

#         occurred_at=now,

#         sender_is_external=False,

#         recipient_count=1,

#         artifact_count=0,

#         messenger_previous_interaction_count=84,

#         messenger_days_since_last_interaction=1,

#         messenger_is_group_chat=False,

#         processing_status="routed",

#         routing_status=(
#             "analysis_required"
#         ),

#         routing_risk_score=75,

#         routing_reasons=[
#             {
#                 "code": (
#                     "contains_url"
#                 ),

#                 "category": (
#                     "content"
#                 ),

#                 "title": (
#                     "Сообщение содержит URL"
#                 ),

#                 "score": 30,
#             },

#             {
#                 "code": (
#                     "credential_request"
#                 ),

#                 "category": (
#                     "social_engineering"
#                 ),

#                 "title": (
#                     "Обнаружены признаки "
#                     "запроса "
#                     "аутентификационных данных"
#                 ),

#                 "score": 30,
#             },

#             {
#                 "code": (
#                     "urgency_or_threat"
#                 ),

#                 "category": (
#                     "social_engineering"
#                 ),

#                 "title": (
#                     "Обнаружены признаки "
#                     "срочности или угрозы"
#                 ),

#                 "score": 15,
#             },
#         ],

#         fast_risk_score=None,

#         fast_risk_level=None,

#         deep_triggered=False,

#         deep_trigger_reasons=[],

#         decision=None,

#         decision_reasons=[],
#     )

#     with Session(
#         bind=test_engine
#     ) as database:

#         database.add_all(
#             [
#                 email,
#                 messenger,
#             ]
#         )

#         database.commit()


# def test_security_events_page_uses_real_records() -> None:

#     clear_database()
#     seed_security_events()

#     with create_test_client() as client:

#         response = client.get(
#             "/security/events"
#         )

#     assert (
#         response.status_code
#         == 200
#     )

#     html = response.text

#     assert (
#         "События безопасности"
#         in html
#     )

#     assert (
#         "mail_collector_demo"
#         in html
#     )

#     assert (
#         "messenger_demo"
#         in html
#     )

#     assert (
#         "80"
#         in html
#     )

#     assert (
#         "75"
#         in html
#     )

#     assert (
#         "Сообщение содержит URL"
#         in html
#     )

#     assert (
#         "Обнаружены признаки "
#         "запроса "
#         "аутентификационных данных"
#         in html
#     )


# def test_security_events_email_filter() -> None:

#     clear_database()
#     seed_security_events()

#     with create_test_client() as client:

#         response = client.get(
#             "/security/events"
#             "?channel=email"
#         )

#     assert (
#         response.status_code
#         == 200
#     )

#     html = response.text

#     assert (
#         "mail_collector_demo"
#         in html
#     )

#     assert (
#         "messenger_demo"
#         not in html
#     )


# def test_security_events_messenger_filter() -> None:

#     clear_database()
#     seed_security_events()

#     with create_test_client() as client:

#         response = client.get(
#             "/security/events"
#             "?channel=corporate_messenger"
#         )

#     assert (
#         response.status_code
#         == 200
#     )

#     html = response.text

#     assert (
#         "messenger_demo"
#         in html
#     )

#     assert (
#         "mail_collector_demo"
#         not in html
#     )


# def test_security_events_invalid_filter_is_rejected() -> None:

#     clear_database()

#     with create_test_client() as client:

#         response = client.get(
#             "/security/events"
#             "?channel=telegram"
#         )

#     assert (
#         response.status_code
#         == 422
#     )


# def test_security_events_empty_state() -> None:

#     clear_database()

#     with create_test_client() as client:

#         response = client.get(
#             "/security/events"
#         )

#     assert (
#         response.status_code
#         == 200
#     )

#     assert (
#         "Событий пока нет"
#         in response.text
#     )


# def test_security_page_does_not_render_raw_message_text() -> None:

#     clear_database()
#     seed_security_events()

#     raw_message = (
#         "Срочно перейди по ссылке "
#         "и введи секретный пароль."
#     )

#     with create_test_client() as client:

#         response = client.get(
#             "/security/events"
#         )

#     assert (
#         response.status_code
#         == 200
#     )

#     assert (
#         raw_message
#         not in response.text
#     )

from __future__ import annotations

from datetime import (
    datetime,
    timezone,
)

from fastapi import FastAPI
from fastapi.staticfiles import (
    StaticFiles,
)
from fastapi.testclient import (
    TestClient,
)
from sqlalchemy import (
    create_engine,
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
from app.db.session import (
    get_db,
)
from app.web.security_routes import (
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


def override_get_db():

    database = Session(
        bind=test_engine
    )

    try:
        yield database

    finally:
        database.close()


def create_test_client() -> TestClient:

    test_app = FastAPI()

    test_app.mount(
        "/static",
        StaticFiles(
            directory="app/static"
        ),
        name="static",
    )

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


def seed_security_events() -> None:

    now = datetime(
        2026,
        9,
        13,
        12,
        0,
        tzinfo=timezone.utc,
    )

    email = SecurityEventRecord(
        event_id=(
            "11111111-1111-4111-"
            "8111-111111111111"
        ),

        schema_version="1.0",

        channel="email",

        source_system=(
            "mail_collector_demo"
        ),

        event_type="message",

        occurred_at=now,

        sender_is_external=True,

        recipient_count=1,

        artifact_count=1,

        processing_status=(
            "fast_completed"
        ),

        routing_status=(
            "not_applicable"
        ),

        routing_risk_score=None,

        routing_reasons=[],

        fast_risk_score=80,

        fast_risk_level="high",

        deep_triggered=False,

        deep_trigger_reasons=[],

        decision=None,

        decision_reasons=[],
    )

    messenger = SecurityEventRecord(
        event_id=(
            "22222222-2222-4222-"
            "8222-222222222222"
        ),

        schema_version="1.0",

        channel=(
            "corporate_messenger"
        ),

        source_system=(
            "messenger_demo"
        ),

        event_type="message",

        occurred_at=now,

        sender_is_external=False,

        recipient_count=1,

        artifact_count=0,

        messenger_previous_interaction_count=84,

        messenger_days_since_last_interaction=1,

        messenger_is_group_chat=False,

        processing_status=(
            "fast_completed"
        ),

        routing_status=(
            "analysis_required"
        ),

        routing_risk_score=75,

        routing_reasons=[
            {
                "code": (
                    "contains_url"
                ),

                "category": (
                    "content"
                ),

                "title": (
                    "Сообщение содержит URL"
                ),

                "score": 30,
            },

            {
                "code": (
                    "credential_request"
                ),

                "category": (
                    "social_engineering"
                ),

                "title": (
                    "Обнаружены признаки "
                    "запроса "
                    "аутентификационных данных"
                ),

                "score": 30,
            },

            {
                "code": (
                    "urgency_or_threat"
                ),

                "category": (
                    "social_engineering"
                ),

                "title": (
                    "Обнаружены признаки "
                    "срочности или угрозы"
                ),

                "score": 15,
            },
        ],

        # Routing = 75 остаётся отдельно.
        # Fast = 68 — результат Text Analyzer.
        fast_risk_score=68,

        fast_risk_level="high",

        deep_triggered=False,

        deep_trigger_reasons=[],

        decision=None,

        decision_reasons=[],
    )

    filtered_messenger = SecurityEventRecord(
        event_id=(
            "33333333-3333-4333-"
            "8333-333333333333"
        ),

        schema_version="1.0",

        channel=(
            "corporate_messenger"
        ),

        source_system=(
            "messenger_demo"
        ),

        event_type="message",

        occurred_at=now,

        sender_is_external=False,

        recipient_count=1,

        artifact_count=0,

        messenger_previous_interaction_count=84,

        messenger_days_since_last_interaction=1,

        messenger_is_group_chat=False,

        processing_status="routed",

        routing_status="filtered",

        routing_risk_score=0,

        routing_reasons=[],

        fast_risk_score=None,

        fast_risk_level=None,

        deep_triggered=False,

        deep_trigger_reasons=[],

        decision=None,

        decision_reasons=[],
    )

    with Session(
        bind=test_engine
    ) as database:

        database.add_all(
            [
                email,
                messenger,
                filtered_messenger,
            ]
        )

        database.commit()


def test_security_events_page_uses_real_records() -> None:

    clear_database()
    seed_security_events()

    with create_test_client() as client:

        response = client.get(
            "/security/events"
        )

    assert (
        response.status_code
        == 200
    )

    html = response.text

    assert (
        "События безопасности"
        in html
    )

    assert (
        "mail_collector_demo"
        in html
    )

    assert (
        "messenger_demo"
        in html
    )

    assert (
        "Fast phishing risk"
        in html
    )

    assert (
        "Сообщение содержит URL"
        in html
    )

    assert (
        "Обнаружены признаки "
        "запроса "
        "аутентификационных данных"
        in html
    )


def test_messenger_page_shows_routing_and_fast_separately() -> None:

    clear_database()
    seed_security_events()

    with create_test_client() as client:

        response = client.get(
            "/security/events"
            "?channel=corporate_messenger"
        )

    assert (
        response.status_code
        == 200
    )

    html = response.text

    assert (
        "Routing score"
        in html
    )

    assert (
        "Fast phishing risk"
        in html
    )

    assert (
        ">75<"
        in html.replace(
            "\n",
            ""
        ).replace(
            " ",
            ""
        )
    )

    assert (
        ">68<"
        in html.replace(
            "\n",
            ""
        ).replace(
            " ",
            ""
        )
    )


def test_filtered_messenger_shows_fast_was_not_started() -> None:

    clear_database()
    seed_security_events()

    with create_test_client() as client:

        response = client.get(
            "/security/events"
            "?channel=corporate_messenger"
        )

    assert (
        response.status_code
        == 200
    )

    assert (
        "Не запускался"
        in response.text
    )

    assert (
        "Routing не потребовал "
        "тяжёлого анализа"
        in response.text
    )


def test_security_events_email_filter() -> None:

    clear_database()
    seed_security_events()

    with create_test_client() as client:

        response = client.get(
            "/security/events"
            "?channel=email"
        )

    assert (
        response.status_code
        == 200
    )

    html = response.text

    assert (
        "mail_collector_demo"
        in html
    )

    assert (
        "messenger_demo"
        not in html
    )


def test_security_events_messenger_filter() -> None:

    clear_database()
    seed_security_events()

    with create_test_client() as client:

        response = client.get(
            "/security/events"
            "?channel=corporate_messenger"
        )

    assert (
        response.status_code
        == 200
    )

    html = response.text

    assert (
        "messenger_demo"
        in html
    )

    assert (
        "mail_collector_demo"
        not in html
    )


def test_security_events_invalid_filter_is_rejected() -> None:

    clear_database()

    with create_test_client() as client:

        response = client.get(
            "/security/events"
            "?channel=telegram"
        )

    assert (
        response.status_code
        == 422
    )


def test_security_events_empty_state() -> None:

    clear_database()

    with create_test_client() as client:

        response = client.get(
            "/security/events"
        )

    assert (
        response.status_code
        == 200
    )

    assert (
        "Событий пока нет"
        in response.text
    )


def test_security_page_does_not_render_raw_message_text() -> None:

    clear_database()
    seed_security_events()

    raw_message = (
        "Срочно перейди по ссылке "
        "и введи секретный пароль."
    )

    with create_test_client() as client:

        response = client.get(
            "/security/events"
        )

    assert (
        response.status_code
        == 200
    )

    assert (
        raw_message
        not in response.text
    )