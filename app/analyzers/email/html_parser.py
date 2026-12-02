from __future__ import annotations

import re

from html.parser import HTMLParser


IGNORED_TAGS = {
    "script",
    "style",
    "noscript",
}


class SafeEmailHtmlParser(
    HTMLParser
):
    """
    Извлекает из HTML:

    - видимый текст;
    - HTTP/HTTPS-ссылки.

    HTML не выполняется и не отображается
    браузером во время анализа.
    """

    def __init__(
        self,
    ) -> None:
        super().__init__(
            convert_charrefs=True
        )

        self.text_parts: list[str] = []

        self.links: list[str] = []

        self._ignored_depth = 0

    def handle_starttag(
        self,
        tag: str,
        attrs: list[
            tuple[str, str | None]
        ],
    ) -> None:
        normalized_tag = (
            tag
            .strip()
            .lower()
        )

        if normalized_tag in IGNORED_TAGS:
            self._ignored_depth += 1
            return

        if (
            normalized_tag != "a"
            or self._ignored_depth > 0
        ):
            return

        attributes = dict(
            attrs
        )

        href = str(
            attributes.get(
                "href",
                "",
            )
            or ""
        ).strip()

        if href.lower().startswith(
            (
                "http://",
                "https://",
            )
        ):
            self.links.append(
                href
            )

    def handle_endtag(
        self,
        tag: str,
    ) -> None:
        normalized_tag = (
            tag
            .strip()
            .lower()
        )

        if (
            normalized_tag
            in IGNORED_TAGS
            and self._ignored_depth > 0
        ):
            self._ignored_depth -= 1

    def handle_data(
        self,
        data: str,
    ) -> None:
        if self._ignored_depth > 0:
            return

        prepared = (
            data.strip()
        )

        if prepared:
            self.text_parts.append(
                prepared
            )


def normalize_visible_html_text(
    text: str,
) -> str:
    """
    Нормализует извлечённый HTML-текст.
    """

    return re.sub(
        r"\s+",
        " ",
        text,
    ).strip()


def extract_text_and_links_from_html(
    html: str,
) -> tuple[
    str,
    list[str],
]:
    """
    Безопасно извлекает текст
    и HTTP/HTTPS href из HTML.
    """

    parser = SafeEmailHtmlParser()

    try:
        parser.feed(
            html
        )

        parser.close()

    except Exception:
        # Повреждённый HTML не должен
        # останавливать разбор всего письма.
        pass

    visible_text = (
        normalize_visible_html_text(
            " ".join(
                parser.text_parts
            )
        )
    )

    unique_links: list[str] = []

    seen: set[str] = set()

    for link in parser.links:
        comparison_key = (
            link.strip()
        )

        if (
            not comparison_key
            or comparison_key in seen
        ):
            continue

        seen.add(
            comparison_key
        )

        unique_links.append(
            comparison_key
        )

    return (
        visible_text,
        unique_links,
    )