from __future__ import annotations

from app.analyzers.file.deep_document_selector import (
    MAX_DEEP_FRAGMENTS,
    MAX_SUSPICIOUS_CONTEXT_FRAGMENTS,
    select_deep_document_fragments,
)


def build_long_text() -> str:
    return (
        "BEGIN "
        + ("обычный текст " * 500)
        + " MIDDLE "
        + ("деловой документ " * 500)
        + " END "
    )


def test_short_document_uses_single_fragment() -> None:

    result = (
        select_deep_document_fragments(
            "Короткий обычный документ."
        )
    )

    assert (
        len(
            result.fragments
        )
        == 1
    )

    assert (
        result.fragments[
            0
        ].position_label
        == "Весь документ"
    )


def test_long_document_contains_representative_fragments() -> None:

    result = (
        select_deep_document_fragments(
            build_long_text()
        )
    )

    labels = {
        fragment.position_label
        for fragment
        in result.fragments
    }

    assert "Начало" in labels
    assert "Середина" in labels
    assert "Конец" in labels


def test_url_context_can_be_selected() -> None:

    text = (
        ("обычный текст " * 200)
        + "https://example.test/login"
        + (" продолжение " * 200)
    )

    result = (
        select_deep_document_fragments(
            text
        )
    )

    sources = {
        fragment.source
        for fragment
        in result.fragments
    }

    assert (
        "url_context"
        in sources
    )


def test_suspicious_context_can_be_selected() -> None:

    text = (
        ("обычный документ " * 180)
        + (
            "СРОЧНО подтвердите пароль "
            "и учетную запись немедленно."
        )
        + (" обычный текст " * 180)
    )

    result = (
        select_deep_document_fragments(
            text
        )
    )

    sources = {
        fragment.source
        for fragment
        in result.fragments
    }

    assert (
        "suspicious_context"
        in sources
    )


def test_fragment_count_is_limited() -> None:

    text = (
        (
            "СРОЧНО https://example.test "
            "password payment verify "
        )
        * 500
    )

    result = (
        select_deep_document_fragments(
            text
        )
    )

    assert (
        len(
            result.fragments
        )
        <= MAX_DEEP_FRAGMENTS
    )

    assert (
        result.selection_limited
        is True
    )


def test_selected_fragments_do_not_duplicate_same_window() -> None:

    text = (
        "СРОЧНО пароль payment verify "
        * 200
    )

    result = (
        select_deep_document_fragments(
            text
        )
    )

    ranges = {
        (
            fragment.start,
            fragment.end,
        )
        for fragment
        in result.fragments
    }

    assert (
        len(
            ranges
        )
        == len(
            result.fragments
        )
    )


def test_neighboring_suspicious_regions_are_compacted() -> None:

    text = (
        (
            "СРОЧНО подтвердите пароль "
            "немедленно. "
        )
        * 500
    )

    result = (
        select_deep_document_fragments(
            text
        )
    )

    suspicious_fragments = [
        fragment
        for fragment
        in result.fragments
        if fragment.source
        == "suspicious_context"
    ]

    assert (
        len(
            suspicious_fragments
        )
        <= MAX_SUSPICIOUS_CONTEXT_FRAGMENTS
    )