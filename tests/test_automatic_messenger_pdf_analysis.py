from __future__ import annotations

import hashlib

from pathlib import Path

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
from app.intake.schemas import (
    parse_normalized_event,
)
from app.services.automatic_messenger_artifact_service import (
    resolve_messenger_pdf_artifact,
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


def test_resolver_reads_real_messenger_pdf(
    monkeypatch,
    tmp_path: Path,
) -> None:

    raw_pdf = (
        b"%PDF-1.4\n"
        b"synthetic messenger pdf\n"
    )

    pdf_path = (
        tmp_path
        / "attachment.pdf"
    )

    pdf_path.write_bytes(
        raw_pdf
    )

    monkeypatch.setattr(
        (
            "app.services."
            "automatic_messenger_artifact_service."
            "MESSENGER_FIXTURE_DIR"
        ),
        tmp_path.resolve(),
    )

    artifact = {
        "type": "pdf",

        "ref": (
            "collector://messenger/"
            "attachment.pdf"
        ),

        "filename": (
            "attachment.pdf"
        ),

        "sha256": (
            hashlib.sha256(
                raw_pdf
            ).hexdigest()
        ),

        "size_bytes": len(
            raw_pdf
        ),
    }

    result = (
        resolve_messenger_pdf_artifact(
            artifact=artifact
        )
    )

    assert (
        result.raw_pdf
        == raw_pdf
    )

    assert (
        result.filename
        == "attachment.pdf"
    )

    assert (
        result.size_bytes
        == len(
            raw_pdf
        )
    )


def test_resolver_rejects_wrong_sha256(
    monkeypatch,
    tmp_path: Path,
) -> None:

    raw_pdf = (
        b"%PDF-1.4\nfixture"
    )

    pdf_path = (
        tmp_path
        / "attachment.pdf"
    )

    pdf_path.write_bytes(
        raw_pdf
    )

    monkeypatch.setattr(
        (
            "app.services."
            "automatic_messenger_artifact_service."
            "MESSENGER_FIXTURE_DIR"
        ),
        tmp_path.resolve(),
    )

    artifact = {
        "type": "pdf",

        "ref": (
            "collector://messenger/"
            "attachment.pdf"
        ),

        "filename": (
            "attachment.pdf"
        ),

        "sha256": "0" * 64,

        "size_bytes": len(
            raw_pdf
        ),
    }

    try:
        resolve_messenger_pdf_artifact(
            artifact=artifact
        )

    except ValueError:
        return

    raise AssertionError(
        "Resolver должен отклонять "
        "неверный SHA-256."
    )


def test_resolver_rejects_wrong_size(
    monkeypatch,
    tmp_path: Path,
) -> None:

    raw_pdf = (
        b"%PDF-1.4\nfixture"
    )

    pdf_path = (
        tmp_path
        / "attachment.pdf"
    )

    pdf_path.write_bytes(
        raw_pdf
    )

    monkeypatch.setattr(
        (
            "app.services."
            "automatic_messenger_artifact_service."
            "MESSENGER_FIXTURE_DIR"
        ),
        tmp_path.resolve(),
    )

    artifact = {
        "type": "pdf",

        "ref": (
            "collector://messenger/"
            "attachment.pdf"
        ),

        "filename": (
            "attachment.pdf"
        ),

        "sha256": (
            hashlib.sha256(
                raw_pdf
            ).hexdigest()
        ),

        "size_bytes": (
            len(raw_pdf)
            + 1
        ),
    }

    try:
        resolve_messenger_pdf_artifact(
            artifact=artifact
        )

    except ValueError:
        return

    raise AssertionError(
        "Resolver должен отклонять "
        "неверный размер."
    )


def test_resolver_rejects_path_traversal(
    monkeypatch,
    tmp_path: Path,
) -> None:

    monkeypatch.setattr(
        (
            "app.services."
            "automatic_messenger_artifact_service."
            "MESSENGER_FIXTURE_DIR"
        ),
        tmp_path.resolve(),
    )

    artifact = {
        "type": "pdf",

        "ref": (
            "collector://messenger/"
            "../secret.pdf"
        ),

        "filename": (
            "secret.pdf"
        ),
    }

    try:
        resolve_messenger_pdf_artifact(
            artifact=artifact
        )

    except ValueError:
        return

    raise AssertionError(
        "Path traversal должен "
        "быть отклонён."
    )