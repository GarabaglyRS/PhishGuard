# from __future__ import annotations

# import hashlib

# from types import SimpleNamespace

# import pytest

# from fastapi import FastAPI
# from fastapi.testclient import TestClient

# from sqlalchemy import create_engine, select
# from sqlalchemy.orm import Session
# from sqlalchemy.pool import StaticPool

# from app.api import (
#     pdf_deep_analysis as api,
# )
# from app.db.base import Base
# from app.db.models.analysis import (
#     AnalysisJobRecord,
#     FileAnalysisRecord,
# )
# from app.db.session import get_db
# from app.services.analysis_job_service import (
#     create_analysis_job,
# )
# from app.services import (
#     pdf_deep_handoff_service as handoff,
# )


# OWNER = "11111111-1111-4111-8111-111111111111"
# OTHER = "22222222-2222-4222-8222-222222222222"

# RAW = b"%PDF-1.4\nprivate fixture\n%%EOF"

# SHA = hashlib.sha256(
#     RAW
# ).hexdigest()


# def test_cache_is_bounded_and_expires():
#     now = [100.0]

#     store = handoff.PdfDeepHandoffStore(
#         ttl_seconds=20,
#         pending_ttl_seconds=30,
#         max_total_bytes=100,
#         max_entries=2,
#         clock=lambda: now[0],
#         schedule_cleanup=False,
#     )

#     for job in ("a", "b", "c"):
#         assert store.offer(
#             job_id=job,
#             owner_session_id=OWNER,
#             raw_pdf=RAW,
#             file_sha256=SHA,
#         )

#     assert store.lookup(
#         job_id="a",
#         owner_session_id=OWNER,
#         file_sha256=SHA,
#         size_bytes=len(RAW),
#     )[0] == "missing"

#     assert store.peek(
#         job_id="c",
#         owner_session_id=OWNER,
#         file_sha256=SHA,
#         size_bytes=len(RAW),
#     ) is None

#     assert store.activate(
#         job_id="c",
#         owner_session_id=OWNER,
#         file_sha256=SHA,
#     )

#     assert store.peek(
#         job_id="c",
#         owner_session_id=OTHER,
#         file_sha256=SHA,
#         size_bytes=len(RAW),
#     ) is None

#     assert store.peek(
#         job_id="c",
#         owner_session_id=OWNER,
#         file_sha256="0" * 64,
#         size_bytes=len(RAW),
#     ) is None

#     assert store.peek(
#         job_id="c",
#         owner_session_id=OWNER,
#         file_sha256=SHA,
#         size_bytes=len(RAW),
#     ) == RAW

#     now[0] += 21

#     assert store.lookup(
#         job_id="c",
#         owner_session_id=OWNER,
#         file_sha256=SHA,
#         size_bytes=len(RAW),
#     )[0] == "missing"


# @pytest.fixture
# def case(monkeypatch):
#     engine = create_engine(
#         "sqlite://",
#         connect_args={
#             "check_same_thread": False,
#         },
#         poolclass=StaticPool,
#     )

#     Base.metadata.create_all(engine)

#     with Session(engine) as database:
#         source = FileAnalysisRecord(
#             file_sha256=SHA,
#             detected_type="pdf",
#             extension=".pdf",
#             size_bytes=len(RAW),
#             extension_matches_content=True,
#             final_score=67,
#             risk_level="high",
#             verdict="suspicious",
#             analyzer_version="test",
#         )

#         database.add(source)
#         database.commit()
#         database.refresh(source)

#         parent = create_analysis_job(
#             database=database,
#             owner_session_id=OWNER,
#             analysis_type="file",
#             mode="fast",
#         )

#         parent.result_record_id = source.id
#         parent.result_score = 67
#         parent.result_risk_level = "high"
#         parent.status = "completed"

#         database.commit()

#         ids = (
#             parent.id,
#             source.id,
#         )

#     store = handoff.PdfDeepHandoffStore(
#         schedule_cleanup=False
#     )

#     monkeypatch.setattr(
#         handoff,
#         "pdf_deep_handoff_store",
#         store,
#     )

#     monkeypatch.setattr(
#         api,
#         "pdf_deep_handoff_store",
#         store,
#     )

#     app = FastAPI()
#     app.include_router(api.router)

#     def override_db():
#         with Session(engine) as database:
#             yield database

#     app.dependency_overrides[
#         get_db
#     ] = override_db

#     monkeypatch.setattr(
#         api,
#         "_session",
#         lambda request: (
#             OWNER,
#             False,
#         ),
#     )

#     monkeypatch.setattr(
#         api,
#         "inspect_file",
#         lambda *, raw_file, filename: SimpleNamespace(
#             detected_type="pdf",
#             extension_matches_content=True,
#             sha256=hashlib.sha256(
#                 raw_file
#             ).hexdigest(),
#         ),
#     )

#     calls = []

#     monkeypatch.setattr(
#         api,
#         "run_pdf_deep_job",
#         lambda **kwargs: calls.append(kwargs),
#     )

#     with TestClient(app) as client:
#         yield client, engine, ids, store, calls

#     engine.dispose()


# def post(client, path):
#     return client.post(
#         path,
#         headers={
#             "Origin": "http://testserver",
#         },
#     )


# def make_ready(case):
#     _, _, ids, store, _ = case

#     store.offer(
#         job_id=ids[0],
#         owner_session_id=OWNER,
#         raw_pdf=RAW,
#         file_sha256=SHA,
#     )

#     store.activate(
#         job_id=ids[0],
#         owner_session_id=OWNER,
#         file_sha256=SHA,
#     )


# def test_one_click_uses_original_bytes_and_preserves_fast(
#     case,
# ):
#     client, engine, ids, store, calls = case

#     make_ready(case)

#     source = client.get(
#         f"/api/v1/deep/pdf/{ids[0]}"
#     ).json()["source"]

#     assert source["instant_deep_available"] is True

#     assert "private fixture" not in str(source)

#     response = post(
#         client,
#         f"/api/v1/deep/pdf/{ids[0]}/from-fast",
#     )

#     assert response.status_code == 202
#     assert response.json()["created"] is True

#     assert calls[0]["raw_pdf"] == RAW

#     assert (
#         calls[0]["source_record_id"]
#         == ids[1]
#     )

#     assert store.lookup(
#         job_id=ids[0],
#         owner_session_id=OWNER,
#         file_sha256=SHA,
#         size_bytes=len(RAW),
#     )[0] == "missing"

#     with Session(engine) as database:
#         parent = database.get(
#             AnalysisJobRecord,
#             ids[0],
#         )

#         source_record = database.get(
#             FileAnalysisRecord,
#             ids[1],
#         )

#         assert (
#             parent.result_score
#             == source_record.final_score
#             == 67
#         )

#         deep = database.execute(
#             select(AnalysisJobRecord)
#             .where(
#                 AnalysisJobRecord.mode
#                 == "deep"
#             )
#         ).scalars().one()

#         assert deep.parent_job_id == parent.id


# def test_active_job_is_reused_without_source(
#     case,
# ):
#     client, engine, ids, store, calls = case

#     with Session(engine) as database:
#         deep = create_analysis_job(
#             database=database,
#             owner_session_id=OWNER,
#             analysis_type="file",
#             mode="deep",
#             parent_job_id=ids[0],
#         )

#         deep_id = deep.id

#     response = post(
#         client,
#         f"/api/v1/deep/pdf/{ids[0]}/from-fast",
#     )

#     assert response.status_code == 200
#     assert response.json()["job_id"] == deep_id
#     assert response.json()["created"] is False
#     assert calls == []


# def test_expired_source_and_other_owner(
#     case,
#     monkeypatch,
# ):
#     client, engine, ids, store, calls = case

#     assert post(
#         client,
#         f"/api/v1/deep/pdf/{ids[0]}/from-fast",
#     ).status_code == 409

#     make_ready(case)

#     monkeypatch.setattr(
#         api,
#         "_session",
#         lambda request: (
#             OTHER,
#             False,
#         ),
#     )

#     assert post(
#         client,
#         f"/api/v1/deep/pdf/{ids[0]}/from-fast",
#     ).status_code == 404

#     assert calls == []


# def test_wrong_upload_rejected_even_with_active_job(
#     case,
# ):
#     client, engine, ids, store, calls = case

#     with Session(engine) as database:
#         create_analysis_job(
#             database=database,
#             owner_session_id=OWNER,
#             analysis_type="file",
#             mode="deep",
#             parent_job_id=ids[0],
#         )

#     response = client.post(
#         f"/api/v1/deep/pdf/{ids[0]}",
#         files={
#             "file": (
#                 "document.pdf",
#                 b"%PDF-1.4\ndifferent\n%%EOF",
#                 "application/pdf",
#             )
#         },
#         headers={
#             "Origin": "http://testserver",
#         },
#     )

#     assert response.status_code == 400
#     assert calls == []


# def test_reupload_fallback_and_same_origin(
#     case,
# ):
#     client, engine, ids, store, calls = case

#     assert client.post(
#         f"/api/v1/deep/pdf/{ids[0]}/from-fast"
#     ).status_code == 403

#     assert post(
#         client,
#         f"/api/v1/deep/pdf/{ids[0]}/from-fast",
#     ).status_code == 409

#     response = client.post(
#         f"/api/v1/deep/pdf/{ids[0]}",
#         files={
#             "file": (
#                 "document.pdf",
#                 RAW,
#                 "application/pdf",
#             )
#         },
#         headers={
#             "Origin": "http://testserver",
#         },
#     )

#     assert response.status_code == 202
#     assert calls[0]["raw_pdf"] == RAW

from __future__ import annotations

import hashlib

from types import SimpleNamespace

import pytest

from fastapi import FastAPI
from fastapi.testclient import TestClient

from sqlalchemy import (
    create_engine,
    select,
)
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.api import (
    pdf_deep_analysis as api,
)
from app.db.base import Base
from app.db.models.analysis import (
    AnalysisJobRecord,
    FileAnalysisRecord,
)
from app.db.session import get_db
from app.services.analysis_job_service import (
    create_analysis_job,
)
from app.services import (
    pdf_deep_handoff_service as handoff,
)


OWNER = (
    "11111111-1111-4111-"
    "8111-111111111111"
)

OTHER = (
    "22222222-2222-4222-"
    "8222-222222222222"
)


RAW = (
    b"%PDF-1.4\n"
    b"private fixture\n"
    b"%%EOF"
)


SHA = (
    hashlib.sha256(
        RAW
    )
    .hexdigest()
)


def test_cache_is_bounded_and_does_not_expire():
    """
    Handoff больше не имеет TTL.

    Старые constructor parameters
    ttl_seconds / clock оставлены
    для backward compatibility,
    но время не удаляет ready source.
    """

    now = [
        100.0
    ]

    store = (
        handoff.PdfDeepHandoffStore(
            ttl_seconds=20,

            pending_ttl_seconds=30,

            max_total_bytes=100,

            max_entries=2,

            clock=lambda: now[0],

            schedule_cleanup=False,
        )
    )

    # Проверяем bounded cache.
    for job in (
        "a",
        "b",
        "c",
    ):

        assert store.offer(
            job_id=job,

            owner_session_id=(
                OWNER
            ),

            raw_pdf=RAW,

            file_sha256=(
                SHA
            ),
        )

    # max_entries == 2,
    # поэтому самый старый "a"
    # уже вытеснен.
    assert (
        store.lookup(
            job_id="a",

            owner_session_id=(
                OWNER
            ),

            file_sha256=(
                SHA
            ),

            size_bytes=len(
                RAW
            ),
        )[0]
        == "missing"
    )

    # Пока Fast не завершён,
    # source находится в pending.
    assert (
        store.lookup(
            job_id="c",

            owner_session_id=(
                OWNER
            ),

            file_sha256=(
                SHA
            ),

            size_bytes=len(
                RAW
            ),
        )[0]
        == "pending"
    )

    assert (
        store.peek(
            job_id="c",

            owner_session_id=(
                OWNER
            ),

            file_sha256=(
                SHA
            ),

            size_bytes=len(
                RAW
            ),
        )
        is None
    )

    assert store.activate(
        job_id="c",

        owner_session_id=(
            OWNER
        ),

        file_sha256=(
            SHA
        ),
    )

    # Другой owner не получает source.
    assert (
        store.peek(
            job_id="c",

            owner_session_id=(
                OTHER
            ),

            file_sha256=(
                SHA
            ),

            size_bytes=len(
                RAW
            ),
        )
        is None
    )

    # Неверный SHA не получает source.
    assert (
        store.peek(
            job_id="c",

            owner_session_id=(
                OWNER
            ),

            file_sha256=(
                "0"
                * 64
            ),

            size_bytes=len(
                RAW
            ),
        )
        is None
    )

    # Правильный owner получает
    # оригинальные bytes.
    assert (
        store.peek(
            job_id="c",

            owner_session_id=(
                OWNER
            ),

            file_sha256=(
                SHA
            ),

            size_bytes=len(
                RAW
            ),
        )
        == RAW
    )

    # -----------------------------------------
    # Ключевое новое поведение.
    #
    # Даже если "прошло" очень много времени,
    # source НЕ истекает.
    # -----------------------------------------

    now[0] += (
        24
        * 60
        * 60
        * 30
    )

    assert (
        store.lookup(
            job_id="c",

            owner_session_id=(
                OWNER
            ),

            file_sha256=(
                SHA
            ),

            size_bytes=len(
                RAW
            ),
        )[0]
        == "ready"
    )

    assert (
        store.peek(
            job_id="c",

            owner_session_id=(
                OWNER
            ),

            file_sha256=(
                SHA
            ),

            size_bytes=len(
                RAW
            ),
        )
        == RAW
    )

    # После consume source удаляется.
    store.consume(
        job_id="c",

        owner_session_id=(
            OWNER
        ),

        file_sha256=(
            SHA
        ),

        size_bytes=len(
            RAW
        ),
    )

    assert (
        store.lookup(
            job_id="c",

            owner_session_id=(
                OWNER
            ),

            file_sha256=(
                SHA
            ),

            size_bytes=len(
                RAW
            ),
        )[0]
        == "missing"
    )


@pytest.fixture
def case(
    monkeypatch,
):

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

    with Session(
        engine
    ) as database:

        source = (
            FileAnalysisRecord(
                file_sha256=(
                    SHA
                ),

                detected_type="pdf",

                extension=".pdf",

                size_bytes=len(
                    RAW
                ),

                extension_matches_content=True,

                final_score=67,

                risk_level="high",

                verdict="suspicious",

                analyzer_version="test",
            )
        )

        database.add(
            source
        )

        database.commit()

        database.refresh(
            source
        )

        parent = (
            create_analysis_job(
                database=database,

                owner_session_id=(
                    OWNER
                ),

                analysis_type="file",

                mode="fast",
            )
        )

        parent.result_record_id = (
            source.id
        )

        parent.result_score = 67

        parent.result_risk_level = (
            "high"
        )

        parent.status = (
            "completed"
        )

        database.commit()

        ids = (
            parent.id,
            source.id,
        )

    store = (
        handoff.PdfDeepHandoffStore(
            schedule_cleanup=False
        )
    )

    monkeypatch.setattr(
        handoff,

        "pdf_deep_handoff_store",

        store,
    )

    monkeypatch.setattr(
        api,

        "pdf_deep_handoff_store",

        store,
    )

    app = FastAPI()

    app.include_router(
        api.router
    )

    def override_db():

        with Session(
            engine
        ) as database:

            yield database

    app.dependency_overrides[
        get_db
    ] = override_db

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

        lambda *,
        raw_file,
        filename: (
            SimpleNamespace(
                detected_type="pdf",

                extension_matches_content=True,

                sha256=(
                    hashlib.sha256(
                        raw_file
                    )
                    .hexdigest()
                ),
            )
        ),
    )

    calls = []

    monkeypatch.setattr(
        api,

        "run_pdf_deep_job",

        lambda **kwargs: (
            calls.append(
                kwargs
            )
        ),
    )

    with TestClient(
        app
    ) as client:

        yield (
            client,
            engine,
            ids,
            store,
            calls,
        )

    engine.dispose()


def post(
    client,
    path,
):

    return client.post(
        path,

        headers={
            "Origin": (
                "http://testserver"
            ),
        },
    )


def make_ready(
    case,
):

    (
        _,
        _,
        ids,
        store,
        _,
    ) = case

    store.offer(
        job_id=(
            ids[0]
        ),

        owner_session_id=(
            OWNER
        ),

        raw_pdf=(
            RAW
        ),

        file_sha256=(
            SHA
        ),
    )

    store.activate(
        job_id=(
            ids[0]
        ),

        owner_session_id=(
            OWNER
        ),

        file_sha256=(
            SHA
        ),
    )


def test_one_click_uses_original_bytes_and_preserves_fast(
    case,
):

    (
        client,
        engine,
        ids,
        store,
        calls,
    ) = case

    make_ready(
        case
    )

    source = (
        client.get(
            (
                "/api/v1/deep/pdf/"
                f"{ids[0]}"
            )
        )
        .json()[
            "source"
        ]
    )

    assert (
        source[
            "instant_deep_available"
        ]
        is True
    )

    assert (
        "private fixture"
        not in str(
            source
        )
    )

    # TTL больше нет.
    assert (
        source[
            "instant_deep_expires_at"
        ]
        is None
    )

    response = post(
        client,

        (
            "/api/v1/deep/pdf/"
            f"{ids[0]}"
            "/from-fast"
        ),
    )

    assert (
        response.status_code
        == 202
    )

    assert (
        response.json()[
            "created"
        ]
        is True
    )

    assert (
        calls[0][
            "raw_pdf"
        ]
        == RAW
    )

    assert (
        calls[0][
            "source_record_id"
        ]
        == ids[1]
    )

    # После передачи в Deep
    # source уничтожается.
    assert (
        store.lookup(
            job_id=(
                ids[0]
            ),

            owner_session_id=(
                OWNER
            ),

            file_sha256=(
                SHA
            ),

            size_bytes=len(
                RAW
            ),
        )[0]
        == "missing"
    )

    with Session(
        engine
    ) as database:

        parent = database.get(
            AnalysisJobRecord,
            ids[0],
        )

        source_record = (
            database.get(
                FileAnalysisRecord,
                ids[1],
            )
        )

        assert (
            parent.result_score
            == source_record.final_score
            == 67
        )

        deep = (
            database.execute(
                select(
                    AnalysisJobRecord
                )
                .where(
                    AnalysisJobRecord.mode
                    == "deep"
                )
            )
            .scalars()
            .one()
        )

        assert (
            deep.parent_job_id
            == parent.id
        )


def test_active_job_is_reused_without_source(
    case,
):

    (
        client,
        engine,
        ids,
        store,
        calls,
    ) = case

    with Session(
        engine
    ) as database:

        deep = (
            create_analysis_job(
                database=database,

                owner_session_id=(
                    OWNER
                ),

                analysis_type="file",

                mode="deep",

                parent_job_id=(
                    ids[0]
                ),
            )
        )

        deep_id = deep.id

    response = post(
        client,

        (
            "/api/v1/deep/pdf/"
            f"{ids[0]}"
            "/from-fast"
        ),
    )

    assert (
        response.status_code
        == 200
    )

    assert (
        response.json()[
            "job_id"
        ]
        == deep_id
    )

    assert (
        response.json()[
            "created"
        ]
        is False
    )

    assert (
        calls
        == []
    )


def test_missing_source_and_other_owner(
    case,
    monkeypatch,
):

    (
        client,
        engine,
        ids,
        store,
        calls,
    ) = case

    # Источник ещё не передан
    # в handoff.
    assert (
        post(
            client,

            (
                "/api/v1/deep/pdf/"
                f"{ids[0]}"
                "/from-fast"
            ),
        )
        .status_code
        == 409
    )

    make_ready(
        case
    )

    monkeypatch.setattr(
        api,

        "_session",

        lambda request: (
            OTHER,
            False,
        ),
    )

    assert (
        post(
            client,

            (
                "/api/v1/deep/pdf/"
                f"{ids[0]}"
                "/from-fast"
            ),
        )
        .status_code
        == 404
    )

    assert (
        calls
        == []
    )


def test_wrong_upload_rejected_even_with_active_job(
    case,
):

    (
        client,
        engine,
        ids,
        store,
        calls,
    ) = case

    with Session(
        engine
    ) as database:

        create_analysis_job(
            database=database,

            owner_session_id=(
                OWNER
            ),

            analysis_type="file",

            mode="deep",

            parent_job_id=(
                ids[0]
            ),
        )

    response = client.post(
        (
            "/api/v1/deep/pdf/"
            f"{ids[0]}"
        ),

        files={
            "file": (
                "document.pdf",

                (
                    b"%PDF-1.4\n"
                    b"different\n"
                    b"%%EOF"
                ),

                "application/pdf",
            )
        },

        headers={
            "Origin": (
                "http://testserver"
            ),
        },
    )

    assert (
        response.status_code
        == 400
    )

    assert (
        calls
        == []
    )


def test_reupload_fallback_and_same_origin(
    case,
):

    (
        client,
        engine,
        ids,
        store,
        calls,
    ) = case

    assert (
        client.post(
            (
                "/api/v1/deep/pdf/"
                f"{ids[0]}"
                "/from-fast"
            )
        )
        .status_code
        == 403
    )

    assert (
        post(
            client,

            (
                "/api/v1/deep/pdf/"
                f"{ids[0]}"
                "/from-fast"
            ),
        )
        .status_code
        == 409
    )

    response = client.post(
        (
            "/api/v1/deep/pdf/"
            f"{ids[0]}"
        ),

        files={
            "file": (
                "document.pdf",

                RAW,

                "application/pdf",
            )
        },

        headers={
            "Origin": (
                "http://testserver"
            ),
        },
    )

    assert (
        response.status_code
        == 202
    )

    assert (
        calls[0][
            "raw_pdf"
        ]
        == RAW
    )