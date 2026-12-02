from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.analyzers.url.analyzer import (
    analyze_url,
)
from app.db.base import Base
from app.db.models.analysis import (
    UrlAnalysisRecord,
)
from app.services.analysis_history_service import (
    save_url_analysis,
)


def create_test_database() -> Session:
    """
    Создаёт временную базу в памяти.
    """

    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={
            "check_same_thread": False,
        },
    )

    Base.metadata.create_all(
        bind=engine
    )

    return Session(
        bind=engine
    )


def test_url_analysis_is_saved() -> None:
    database = create_test_database()

    try:
        result = analyze_url(
            "https://example.com/path?"
            "token=secret-value"
        )

        record = save_url_analysis(
            result=result,
            database=database,
        )

        saved_record = database.get(
            UrlAnalysisRecord,
            record.id,
        )

        assert saved_record is not None

        assert (
            saved_record.hostname
            == "example.com"
        )

        assert (
            saved_record.registered_domain
            == "example.com"
        )

        assert len(
            saved_record.url_sha256
        ) == 64

    finally:
        database.close()


def test_secret_query_is_not_saved() -> None:
    database = create_test_database()

    try:
        result = analyze_url(
            "https://example.com/private/path?"
            "token=very-secret-value"
        )

        record = save_url_analysis(
            result=result,
            database=database,
        )

        assert (
            "very-secret-value"
            not in record.safe_url
        )

        assert (
            "token"
            not in record.safe_url
        )

        assert (
            "/private/path"
            not in record.safe_url
        )

        assert (
            record.safe_url
            == "https://example.com/"
        )

    finally:
        database.close()


def test_scores_are_saved() -> None:
    database = create_test_database()

    try:
        result = analyze_url(
            "https://g00gle.com/login"
        )

        record = save_url_analysis(
            result=result,
            database=database,
        )

        assert (
            record.heuristic_score
            == result.heuristic_score
        )

        assert (
            record.final_score
            == result.score
        )

        assert (
            record.risk_level
            == result.risk_level
        )

        assert len(
            record.evidence
        ) >= 1

    finally:
        database.close()