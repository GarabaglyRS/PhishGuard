from __future__ import annotations

import hashlib
import json

from pathlib import Path

import pytest

from app.intake.schemas import (
    NormalizedMessengerEvent,
    parse_normalized_event,
)
from app.services.messenger_routing_service import (
    evaluate_messenger_routing,
)
from collector_stub.events import (
    build_messenger_event,
)


def create_fixture(
    *,
    directory: Path,
    attachment_filename: str,
) -> Path:

    fixture = {
        "message_id": (
            "msg-known-attachment-test"
        ),

        "source_system": (
            "messenger_demo"
        ),

        "timestamp": (
            "2026-09-12T10:35:00+03:00"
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

        "conversation": {
            "conversation_id": (
                "chat-known-attachment-test"
            ),

            "previous_interaction_count": 84,

            "days_since_last_interaction": 1,

            "is_group_chat": False,
        },

        "text": (
            "Привет, посмотри, пожалуйста, "
            "документ во вложении."
        ),

        "attachments": [
            {
                "filename": (
                    attachment_filename
                ),

                "type": "pdf",

                "content_type": (
                    "application/pdf"
                ),
            }
        ],
    }

    fixture_path = (
        directory
        / "known_attachment.json"
    )

    fixture_path.write_text(
        json.dumps(
            fixture,
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    return fixture_path


def test_collector_builds_pdf_artifact_reference(
    tmp_path: Path,
) -> None:

    raw_pdf = (
        b"%PDF-1.4\n"
        b"% synthetic test fixture\n"
    )

    pdf_path = (
        tmp_path
        / "attachment.pdf"
    )

    pdf_path.write_bytes(
        raw_pdf
    )

    fixture_path = (
        create_fixture(
            directory=tmp_path,
            attachment_filename=(
                pdf_path.name
            ),
        )
    )

    data = build_messenger_event(
        fixture_path=fixture_path
    )

    assert (
        len(
            data["artifacts"]
        )
        == 1
    )

    artifact = (
        data["artifacts"][0]
    )

    assert (
        artifact["type"]
        == "pdf"
    )

    assert (
        artifact["filename"]
        == "attachment.pdf"
    )

    assert (
        artifact["content_type"]
        == "application/pdf"
    )

    assert (
        artifact["ref"]
        == (
            "collector://messenger/"
            "attachment.pdf"
        )
    )

    assert (
        artifact["size_bytes"]
        == len(
            raw_pdf
        )
    )

    assert (
        artifact["sha256"]
        == hashlib.sha256(
            raw_pdf
        ).hexdigest()
    )


def test_messenger_attachment_event_matches_normalized_contract(
    tmp_path: Path,
) -> None:

    pdf_path = (
        tmp_path
        / "attachment.pdf"
    )

    pdf_path.write_bytes(
        b"%PDF-1.4\nfixture"
    )

    fixture_path = (
        create_fixture(
            directory=tmp_path,

            attachment_filename=(
                pdf_path.name
            ),
        )
    )

    raw_event = (
        build_messenger_event(
            fixture_path=(
                fixture_path
            )
        )
    )

    event = (
        parse_normalized_event(
            raw_event
        )
    )

    assert isinstance(
        event,
        NormalizedMessengerEvent,
    )

    assert (
        len(
            event.artifacts
        )
        == 1
    )

    assert (
        event.artifacts[0].type
        == "pdf"
    )


def test_attachment_is_only_routing_signal(
    tmp_path: Path,
) -> None:

    pdf_path = (
        tmp_path
        / "attachment.pdf"
    )

    pdf_path.write_bytes(
        b"%PDF-1.4\nfixture"
    )

    fixture_path = (
        create_fixture(
            directory=tmp_path,

            attachment_filename=(
                pdf_path.name
            ),
        )
    )

    raw_event = (
        build_messenger_event(
            fixture_path=(
                fixture_path
            )
        )
    )

    event = (
        parse_normalized_event(
            raw_event
        )
    )

    assert isinstance(
        event,
        NormalizedMessengerEvent,
    )

    result = (
        evaluate_messenger_routing(
            event
        )
    )

    assert (
        result.score
        == 30
    )

    assert (
        result.routing_status
        == "analysis_required"
    )

    assert (
        result.requires_full_analysis
        is True
    )

    assert (
        len(
            result.reasons
        )
        == 1
    )


def test_attachment_path_traversal_is_rejected(
    tmp_path: Path,
) -> None:

    fixture_path = (
        create_fixture(
            directory=tmp_path,

            attachment_filename=(
                "../secret.pdf"
            ),
        )
    )

    with pytest.raises(
        ValueError
    ):
        build_messenger_event(
            fixture_path=(
                fixture_path
            )
        )


def test_attachment_only_fixture_is_supported(
    tmp_path: Path,
) -> None:

    pdf_path = (
        tmp_path
        / "attachment.pdf"
    )

    pdf_path.write_bytes(
        b"%PDF-1.4\nfixture"
    )

    fixture_path = (
        create_fixture(
            directory=tmp_path,

            attachment_filename=(
                pdf_path.name
            ),
        )
    )

    data = json.loads(
        fixture_path.read_text(
            encoding="utf-8"
        )
    )

    data["text"] = None

    fixture_path.write_text(
        json.dumps(
            data,
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    raw_event = (
        build_messenger_event(
            fixture_path=(
                fixture_path
            )
        )
    )

    event = (
        parse_normalized_event(
            raw_event
        )
    )

    assert isinstance(
        event,
        NormalizedMessengerEvent,
    )

    assert (
        event.payload.text
        is None
    )

    assert (
        len(
            event.artifacts
        )
        == 1
    )