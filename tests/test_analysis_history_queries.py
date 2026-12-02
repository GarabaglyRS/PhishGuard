from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.analyzers.url.analyzer import (
    analyze_url,
)
from app.db.base import Base
from app.services.analysis_history_query_service import (
    get_url_analysis_by_id,
    list_url_analyses,
)
from app.services.analysis_history_service import (
    save_url_analysis,
)


def create_test_database() -> Session:
    """
    Создаёт временную SQLite-базу.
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


def test_history_returns_saved_records() -> None:
    database = create_test_database()

    try:
        first_result = analyze_url(
            "https://example.com"
        )

        second_result = analyze_url(
            "https://g00gle.com/login"
        )

        save_url_analysis(
            result=first_result,
            database=database,
        )

        save_url_analysis(
            result=second_result,
            database=database,
        )

        history = list_url_analyses(
            database=database,
            page=1,
            page_size=20,
        )

        assert history.total_items == 2
        assert len(history.items) == 2

    finally:
        database.close()


def test_history_filters_by_domain() -> None:
    database = create_test_database()

    try:
        save_url_analysis(
            result=analyze_url(
                "https://example.com"
            ),
            database=database,
        )

        save_url_analysis(
            result=analyze_url(
                "https://g00gle.com/login"
            ),
            database=database,
        )

        history = list_url_analyses(
            database=database,
            domain_query="g00gle.com",
        )

        assert history.total_items == 1

        assert (
            history.items[0].hostname
            == "g00gle.com"
        )

    finally:
        database.close()


def test_history_filters_by_risk_level() -> None:
    database = create_test_database()

    try:
        save_url_analysis(
            result=analyze_url(
                "https://example.com"
            ),
            database=database,
        )

        save_url_analysis(
            result=analyze_url(
                "https://phishing-example.test/login"
            ),
            database=database,
        )

        history = list_url_analyses(
            database=database,
            risk_level="high",
        )

        assert history.total_items >= 1

        assert all(
            item.risk_level == "high"
            for item in history.items
        )

    finally:
        database.close()


def test_analysis_can_be_opened_by_id() -> None:
    database = create_test_database()

    try:
        record = save_url_analysis(
            result=analyze_url(
                "https://example.com"
            ),
            database=database,
        )

        detail = get_url_analysis_by_id(
            database=database,
            analysis_id=record.id,
        )

        assert detail is not None
        assert detail.id == record.id
        assert detail.hostname == "example.com"

    finally:
        database.close()


def test_detail_does_not_expose_secret_query() -> None:
    database = create_test_database()

    try:
        record = save_url_analysis(
            result=analyze_url(
                "https://example.com/private?"
                "token=secret-value"
            ),
            database=database,
        )

        detail = get_url_analysis_by_id(
            database=database,
            analysis_id=record.id,
        )

        assert detail is not None

        assert (
            "secret-value"
            not in detail.safe_url
        )

        assert (
            "token"
            not in detail.safe_url
        )

    finally:
        database.close()

def test_history_accepts_full_url_as_domain_filter() -> None:
    database = create_test_database()

    try:
        save_url_analysis(
            result=analyze_url(
                "https://example.com/private/path"
            ),
            database=database,
        )

        history = list_url_analyses(
            database=database,
            domain_query=(
                "https://example.com/"
            ),
        )

        assert history.total_items == 1

        assert (
            history.items[0].hostname
            == "example.com"
        )

    finally:
        database.close()


def test_history_accepts_url_with_path_as_filter() -> None:
    database = create_test_database()

    try:
        save_url_analysis(
            result=analyze_url(
                "https://example.com"
            ),
            database=database,
        )

        history = list_url_analyses(
            database=database,
            domain_query=(
                "https://example.com/"
                "private/path?token=hidden"
            ),
        )

        assert history.total_items == 1

    finally:
        database.close()