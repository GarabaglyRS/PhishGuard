from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.analyzers.text.analyzer import (
    analyze_text,
)
from app.db.base import Base
from app.db.models.analysis import (
    TextAnalysisRecord,
)
from app.services.analysis_history_service import (
    save_text_analysis,
)


def create_test_database() -> Session:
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


def test_text_analysis_is_saved() -> None:
    database = create_test_database()

    try:
        result = analyze_text(
            (
                "Срочно перейдите по ссылке "
                "https://g00gle.com/login "
                "и подтвердите данные."
            )
        )

        record = save_text_analysis(
            result=result,
            database=database,
        )

        saved = database.get(
            TextAnalysisRecord,
            record.id,
        )

        assert saved is not None

        assert len(
            saved.text_sha256
        ) == 64

        assert (
            saved.has_urls
            is True
        )

        assert (
            saved.extracted_url_count
            == 1
        )

        assert (
            saved.max_url_score
            >= 45
        )

        assert len(
            saved.url_results
        ) == 1

    finally:
        database.close()


def test_full_text_is_not_saved() -> None:
    database = create_test_database()

    try:
        secret_text = (
            "Мой секретный внутренний код "
            "ABC-SUPER-SECRET-123. "
            "Проверьте https://example.com/"
            "private?token=very-secret"
        )

        result = analyze_text(
            secret_text
        )

        record = save_text_analysis(
            result=result,
            database=database,
        )

        serialized_record = str(
            {
                "evidence": (
                    record.evidence
                ),
                "nlp_categories": (
                    record.nlp_categories
                ),
                "url_results": (
                    record.url_results
                ),
            }
        )

        assert (
            "ABC-SUPER-SECRET-123"
            not in serialized_record
        )

        assert (
            "very-secret"
            not in serialized_record
        )

        assert (
            "/private"
            not in serialized_record
        )

    finally:
        database.close()


def test_text_without_url_has_flag_false() -> None:
    database = create_test_database()

    try:
        result = analyze_text(
            (
                "Здравствуйте. Плановая встреча "
                "состоится завтра утром."
            )
        )

        record = save_text_analysis(
            result=result,
            database=database,
        )

        assert (
            record.has_urls
            is False
        )

        assert (
            record.extracted_url_count
            == 0
        )

        assert (
            record.max_url_score
            == 0
        )

    finally:
        database.close()