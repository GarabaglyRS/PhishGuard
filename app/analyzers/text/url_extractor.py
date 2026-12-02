from __future__ import annotations

import re

from app.analyzers.url.normalizer import (
    UrlNormalizationError,
    normalize_url,
)


MAX_EXTRACTED_URLS = 10


URL_CANDIDATE_PATTERN = re.compile(
    r"""
    https?://
    [^\s<>{}\[\]"']+

    |

    (?<![@\w])
    (?:www\.)?
    (?:
        [a-zA-Z0-9\u0400-\u04FF]
        (?:
            [a-zA-Z0-9\u0400-\u04FF-]{0,61}
            [a-zA-Z0-9\u0400-\u04FF]
        )?
        \.
    )+
    (?:
        [a-zA-Z\u0400-\u04FF]{2,63}
        |
        xn--[a-zA-Z0-9-]{2,59}
    )
    (?::\d{1,5})?
    (?:/[^\s<>{}\[\]"']*)?
    """,
    flags=(
        re.IGNORECASE
        | re.VERBOSE
    ),
)


TRAILING_PUNCTUATION = (
    ".,;:!?)]}»”\"'"
)


def clean_url_candidate(
    candidate: str,
) -> str:
    """
    Удаляет знаки препинания,
    прилепленные к концу URL.
    """

    return (
        candidate
        .strip()
        .rstrip(
            TRAILING_PUNCTUATION
        )
    )


def extract_urls_from_text(
    text: str,
) -> list[str]:
    """
    Извлекает и валидирует URL.

    Одиночные слова вроде «google»
    не рассматриваются как ссылки.
    """

    extracted_urls: list[str] = []

    normalized_seen: set[str] = set()

    for match in (
        URL_CANDIDATE_PATTERN.finditer(
            text
        )
    ):
        candidate = clean_url_candidate(
            match.group(0)
        )

        if not candidate:
            continue

        try:
            normalized = normalize_url(
                candidate
            )

        except UrlNormalizationError:
            continue

        normalized_key = (
            normalized.normalized_url
        )

        if (
            normalized_key
            in normalized_seen
        ):
            continue

        normalized_seen.add(
            normalized_key
        )

        extracted_urls.append(
            candidate
        )

        if (
            len(extracted_urls)
            >= MAX_EXTRACTED_URLS
        ):
            break

    return extracted_urls