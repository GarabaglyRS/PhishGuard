from app.analyzers.file.pdf_analyzer import (
    MAX_PDF_TEXT_FOR_NLP_CHARS,
    MAX_PDF_URLS_FOR_ANALYSIS,
    extract_http_urls_from_text,
    sample_pdf_text_for_analysis,
    select_pdf_url_candidates,
    strip_http_urls_from_text,
)


def test_long_pdf_text_is_sampled() -> None:
    text = (
        "A"
        * 20_000
    )

    sampled, was_limited = (
        sample_pdf_text_for_analysis(
            text
        )
    )

    assert (
        was_limited
        is True
    )

    assert (
        len(sampled)
        <= MAX_PDF_TEXT_FOR_NLP_CHARS
    )


def test_short_pdf_text_is_not_sampled() -> None:
    text = (
        "Обычный короткий текст."
    )

    sampled, was_limited = (
        sample_pdf_text_for_analysis(
            text
        )
    )

    assert (
        sampled
        == text
    )

    assert (
        was_limited
        is False
    )


def test_urls_are_removed_before_text_analyzer() -> None:
    text = (
        "Перейдите на "
        "https://example.com/private?"
        "token=secret "
        "для продолжения."
    )

    prepared = (
        strip_http_urls_from_text(
            text
        )
    )

    assert (
        "https://"
        not in prepared
    )

    assert (
        "token=secret"
        not in prepared
    )

    assert (
        "[URL]"
        in prepared
    )


def test_http_urls_are_extracted() -> None:
    text = (
        "Первая "
        "https://example.com/a "
        "и вторая "
        "https://openai.com/b."
    )

    urls = (
        extract_http_urls_from_text(
            text
        )
    )

    assert (
        "https://example.com/a"
        in urls
    )

    assert (
        "https://openai.com/b"
        in urls
    )


def test_pdf_url_candidates_are_limited() -> None:
    urls = [
        (
            "https://example"
            f"{index}.com/path"
        )
        for index
        in range(50)
    ]

    selected, was_limited = (
        select_pdf_url_candidates(
            annotation_urls=urls,
            text_urls=[],
        )
    )

    assert (
        len(selected)
        == MAX_PDF_URLS_FOR_ANALYSIS
    )

    assert (
        was_limited
        is True
    )


def test_duplicate_pdf_urls_are_removed() -> None:
    selected, was_limited = (
        select_pdf_url_candidates(
            annotation_urls=[
                "https://example.com/a",
            ],

            text_urls=[
                "https://example.com/a",
                "https://example.com/a",
            ],
        )
    )

    assert selected == [
        "https://example.com/a"
    ]

    assert (
        was_limited
        is False
    )