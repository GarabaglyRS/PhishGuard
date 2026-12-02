from __future__ import annotations

import hashlib
import json

from types import SimpleNamespace

import pytest

from sqlalchemy import (
    create_engine,
    func,
    inspect,
    select,
)
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.analyzers.file.deep_document_schemas import (
    DeepDocumentNlpResult,
    DeepFragmentAnalysisResult,
)
from app.db.base import Base
from app.db.models.analysis import (
    AnalysisJobRecord,
    FileAnalysisRecord,
)
from app.db.models.deep_document_analysis import (
    DeepDocumentAnalysisRecord,
)
from app.services.analysis_job_service import (
    create_analysis_job,
)
from app.services.deep_document_history_service import (
    save_deep_document_analysis,
)
from app.services import (
    pdf_deep_job_service as worker,
)


RAW_PDF = (
    b"%PDF-1.4\n"
    b"private test document\n"
    b"%%EOF"
)


OWNER = (
    "11111111-1111-4111-8111-111111111111"
)


def fake_parsed(
    text: str = "ordinary text",
):
    """
    Имитирует результат parser.

    Настоящий PDF Parser отдельно
    проверяется существующими тестами.
    """

    return SimpleNamespace(
        extracted_text=text,
        extracted_text_length=len(text),
        page_count=1,
        pages_with_text=1,
        text_truncated=False,
        text_extraction_error_count=0,
    )


def make_result(
    status: str = "available",
) -> DeepDocumentNlpResult:
    """
    Создаёт тестовый Deep-результат
    без загрузки настоящей mDeBERTa.
    """

    available = (
        status == "available"
    )

    fragments = []

    if available:
        fragments = [
            DeepFragmentAnalysisResult(
                position_label="Начало",
                source="representative",
                start=0,
                end=13,
                phishing_probability=0.6481,
                phishing_probability_percent=64.81,
                risk_score=50,
                predicted_phishing=True,
            )
        ]

    return DeepDocumentNlpResult(
        mode="deep",

        status=status,

        model_name="test-mdeberta",

        phishing_probability=(
            0.5859 if available else None
        ),

        phishing_probability_percent=(
            58.59 if available else None
        ),

        strongest_fragment_probability=(
            0.6481 if available else None
        ),

        strongest_fragment_probability_percent=(
            64.81 if available else None
        ),

        phishing_threshold=0.60,

        strong_fragment_threshold=0.80,

        risk_score=(
            37 if available else None
        ),

        decision=(
            "uncertain" if available else None
        ),

        predicted_phishing=(
            False if available else None
        ),

        supporting_fragment_count=(
            1 if available else 0
        ),

        strong_fragment_count=0,

        uncertain_fragment_count=(
            1 if available else 0
        ),

        aggregation_method=(
            "weighted_top3_with_consensus_v1"
            if available
            else None
        ),

        original_text_length=13,

        candidate_fragment_count=3,

        selected_fragment_count=(
            1 if available else 0
        ),

        selection_limited=True,

        fragments=fragments,

        inference_seconds=0.25,

        message="Тестовый результат.",
    )


@pytest.fixture
def case(
    monkeypatch,
):
    """
    Изолированная SQLite-база.

    Реальная БД проекта не используется.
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

        deep = create_analysis_job(
            database=database,

            owner_session_id=OWNER,

            analysis_type="file",

            mode="deep",

            parent_job_id=parent.id,
        )

        ids = (
            deep.id,
            parent.id,
            source.id,
        )

    monkeypatch.setattr(
        worker,
        "inspect_file",
        lambda *, raw_file, filename: (
            SimpleNamespace(
                detected_type="pdf",

                sha256=hashlib.sha256(
                    raw_file
                ).hexdigest(),

                size_bytes=len(raw_file),
            )
        ),
    )

    monkeypatch.setattr(
        worker,
        "parse_pdf_content",
        lambda raw_pdf: fake_parsed(),
    )

    monkeypatch.setattr(
        worker,
        "analyze_document_with_deep_nlp",
        lambda text: make_result(),
    )

    yield engine, ids

    engine.dispose()


def run_case(
    case,
    *,
    raw=RAW_PDF,
    source_id=None,
):
    engine, ids = case

    return worker.run_pdf_deep_job(
        bind=engine,

        job_id=ids[0],

        raw_pdf=raw,

        filename="document.pdf",

        source_record_id=(
            source_id or ids[2]
        ),
    )


def count_deep_records(
    database: Session,
) -> int:
    return database.scalar(
        select(func.count())
        .select_from(
            DeepDocumentAnalysisRecord
        )
    )


def test_completed_result_is_separate_and_atomic(
    case,
) -> None:

    engine, ids = case

    assert run_case(case) == "completed"

    with Session(engine) as database:

        deep = database.get(
            AnalysisJobRecord,
            ids[0],
        )

        parent = database.get(
            AnalysisJobRecord,
            ids[1],
        )

        source = database.get(
            FileAnalysisRecord,
            ids[2],
        )

        record = database.get(
            DeepDocumentAnalysisRecord,
            deep.result_record_id,
        )

        assert deep.status == "completed"
        assert deep.progress == 100

        assert deep.result_score == 37

        assert deep.result_risk_level is None

        assert record.decision == "uncertain"

        assert (
            record.document_phishing_probability
            == pytest.approx(0.5859)
        )

        assert record.parent_job_id == parent.id

        assert record.source_record_id == source.id

        assert record.analysis_limited is True

        # Исходный Fast-результат не изменён.
        assert parent.result_score == 67

        assert parent.result_risk_level == "high"

        assert source.final_score == 67

        assert source.risk_level == "high"


def test_different_bytes_do_not_start_inference(
    case,
    monkeypatch,
) -> None:

    monkeypatch.setattr(
        worker,
        "analyze_document_with_deep_nlp",
        lambda text: (_ for _ in ()).throw(
            AssertionError(
                "Inference не должен запускаться."
            )
        ),
    )

    result = run_case(
        case,
        raw=(
            b"%PDF-1.4\n"
            b"different\n"
            b"%%EOF"
        ),
    )

    assert result == "failed"

    with Session(case[0]) as database:

        job = database.get(
            AnalysisJobRecord,
            case[1][0],
        )

        assert job.result_record_id is None

        assert count_deep_records(database) == 0


def test_wrong_source_id_is_rejected(
    case,
) -> None:

    result = run_case(
        case,
        source_id=(
            "33333333-3333-4333-8333-333333333333"
        ),
    )

    assert result == "failed"


def test_completed_job_cannot_be_reexecuted(
    case,
    monkeypatch,
) -> None:

    assert run_case(case) == "completed"

    monkeypatch.setattr(
        worker,
        "analyze_document_with_deep_nlp",
        lambda text: (_ for _ in ()).throw(
            AssertionError(
                "Повторный inference."
            )
        ),
    )

    assert run_case(case) == "skipped"

    with Session(case[0]) as database:

        assert count_deep_records(database) == 1


def test_failed_job_cannot_be_reexecuted(
    case,
) -> None:

    assert run_case(
        case,
        raw=b"different",
    ) == "failed"

    assert run_case(case) == "skipped"


def test_unavailable_result_has_no_false_safe_score(
    case,
    monkeypatch,
) -> None:

    monkeypatch.setattr(
        worker,
        "analyze_document_with_deep_nlp",
        lambda text: make_result("unavailable"),
    )

    assert run_case(case) == "failed"

    with Session(case[0]) as database:

        job = database.get(
            AnalysisJobRecord,
            case[1][0],
        )

        record = database.get(
            DeepDocumentAnalysisRecord,
            job.result_record_id,
        )

        assert record.status == "unavailable"

        assert record.decision is None

        assert record.risk_score is None

        assert job.result_score is None

        assert job.result_risk_level is None


def test_empty_result_is_not_treated_as_low_risk(
    case,
    monkeypatch,
) -> None:

    monkeypatch.setattr(
        worker,
        "analyze_document_with_deep_nlp",
        lambda text: make_result("empty"),
    )

    assert run_case(case) == "completed"

    with Session(case[0]) as database:

        job = database.get(
            AnalysisJobRecord,
            case[1][0],
        )

        record = database.get(
            DeepDocumentAnalysisRecord,
            job.result_record_id,
        )

        assert record.status == "empty"

        assert record.analysis_limited is True

        assert job.result_score is None

        assert job.result_risk_level is None


def test_inference_exception_rolls_back_and_marks_failed(
    case,
    monkeypatch,
) -> None:

    monkeypatch.setattr(
        worker,
        "analyze_document_with_deep_nlp",
        lambda text: (_ for _ in ()).throw(
            RuntimeError("PRIVATE SECRET")
        ),
    )

    assert run_case(case) == "failed"

    with Session(case[0]) as database:

        job = database.get(
            AnalysisJobRecord,
            case[1][0],
        )

        assert job.status == "failed"

        assert count_deep_records(database) == 0

        assert (
            "PRIVATE SECRET"
            not in (job.error_message or "")
        )


def test_saver_flush_does_not_commit_and_rolls_back(
    case,
) -> None:

    engine, ids = case

    with Session(engine) as database:

        record = save_deep_document_analysis(
            database=database,

            job_id=ids[0],

            parent_job_id=ids[1],

            source_record_id=ids[2],

            file_sha256=hashlib.sha256(
                RAW_PDF
            ).hexdigest(),

            source_size_bytes=len(RAW_PDF),

            parsed=fake_parsed(
                "PRIVATE SECRET"
            ),

            result=make_result(),

            total_seconds=0.5,
        )

        assert record.id is not None

        database.rollback()

    with Session(engine) as database:

        assert count_deep_records(database) == 0


def test_persisted_data_does_not_contain_raw_text_or_filename(
    case,
) -> None:

    engine, ids = case

    secret = (
        "VERY_PRIVATE_SECRET_TEXT_123456"
    )

    with Session(engine) as database:

        record = save_deep_document_analysis(
            database=database,

            job_id=ids[0],

            parent_job_id=ids[1],

            source_record_id=ids[2],

            file_sha256=hashlib.sha256(
                RAW_PDF
            ).hexdigest(),

            source_size_bytes=len(RAW_PDF),

            parsed=fake_parsed(secret),

            result=make_result(),

            total_seconds=0.5,
        )

        database.commit()

        values = {
            column.name: getattr(
                record,
                column.name,
            )
            for column in record.__table__.columns
        }

        serialized = json.dumps(
            values,
            default=str,
        )

        assert secret not in serialized

        assert "document.pdf" not in serialized

        assert "extracted_text" not in values


def test_existing_table_data_survives_new_table_creation(
    case,
) -> None:

    engine, ids = case

    with Session(engine) as database:

        before = database.get(
            FileAnalysisRecord,
            ids[2],
        ).final_score

    Base.metadata.create_all(engine)

    with Session(engine) as database:

        assert database.get(
            FileAnalysisRecord,
            ids[2],
        ).final_score == before

    assert (
        "deep_document_analyses"
        in inspect(engine).get_table_names()
    )


def test_unique_job_id_prevents_duplicate_results(
    case,
) -> None:

    engine, ids = case

    with Session(engine) as database:

        arguments = {
            "database": database,

            "job_id": ids[0],

            "parent_job_id": ids[1],

            "source_record_id": ids[2],

            "file_sha256": hashlib.sha256(
                RAW_PDF
            ).hexdigest(),

            "source_size_bytes": len(RAW_PDF),

            "parsed": fake_parsed(),

            "result": make_result(),

            "total_seconds": 0.5,
        }

        save_deep_document_analysis(
            **arguments
        )

        database.commit()

        with pytest.raises(IntegrityError):

            save_deep_document_analysis(
                **arguments
            )

        database.rollback()