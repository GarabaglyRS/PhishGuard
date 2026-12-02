from __future__ import annotations

import io

from typing import Any, Iterator

from pypdf import PdfReader
from pypdf.errors import PdfReadError

from app.analyzers.file.pdf_schemas import (
    ParsedPdfContent,
)


MAX_PDF_PAGE_COUNT = 200

MAX_PDF_EXTRACTED_TEXT_CHARS = (
    100_000
)

MAX_PDF_PAGE_CONTENT_BYTES = (
    10
    * 1024
    * 1024
)


class PdfParsingError(
    ValueError
):
    """
    Ошибка безопасного разбора PDF.
    """


def resolve_pdf_object(
    value: Any,
) -> Any:
    """
    Разыменовывает IndirectObject,
    если объект это поддерживает.
    """

    if value is None:
        return None

    try:
        return value.get_object()

    except Exception:
        return value


def iter_action_dictionaries(
    value: Any,
    *,
    depth: int = 0,
    visited: set[int] | None = None,
) -> Iterator[dict]:
    """
    Обходит PDF action и цепочку /Next.

    Глубина ограничена для защиты
    от патологических структур.
    """

    if depth > 8:
        return

    if visited is None:
        visited = set()

    resolved = resolve_pdf_object(
        value
    )

    if resolved is None:
        return

    if isinstance(
        resolved,
        (list, tuple),
    ):
        for item in resolved:
            yield from iter_action_dictionaries(
                item,
                depth=depth + 1,
                visited=visited,
            )

        return

    if not isinstance(
        resolved,
        dict,
    ):
        return

    identity = id(
        resolved
    )

    if identity in visited:
        return

    visited.add(
        identity
    )

    yield resolved

    next_action = (
        resolved.get(
            "/Next"
        )
    )

    if next_action is not None:
        yield from iter_action_dictionaries(
            next_action,
            depth=depth + 1,
            visited=visited,
        )


def normalize_pdf_uri(
    value: Any,
) -> str | None:
    """
    Для анализа принимаем только
    HTTP/HTTPS URI.
    """

    if value is None:
        return None

    prepared = str(
        value
    ).strip()

    if prepared.lower().startswith(
        (
            "http://",
            "https://",
        )
    ):
        return prepared

    return None


def scan_actions(
    value: Any,
) -> tuple[
    bool,
    bool,
    list[str],
]:
    """
    Ищет JavaScript, Launch
    и URI actions.
    """

    has_javascript = False

    has_launch = False

    urls: list[str] = []

    for action in (
        iter_action_dictionaries(
            value
        )
    ):
        action_type = str(
            action.get(
                "/S",
                "",
            )
        )

        if (
            action_type
            == "/JavaScript"
        ):
            has_javascript = True

        elif (
            action_type
            == "/Launch"
        ):
            has_launch = True

        elif (
            action_type
            == "/URI"
        ):
            uri = normalize_pdf_uri(
                action.get(
                    "/URI"
                )
            )

            if uri:
                urls.append(
                    uri
                )

    return (
        has_javascript,
        has_launch,
        urls,
    )


def extract_document_structure(
    reader: PdfReader,
) -> tuple[
    bool,
    bool,
    bool,
    bool,
    int,
    list[str],
]:
    """
    Проверяет действия на уровне
    PDF Catalog и страниц.
    """

    has_javascript = False

    has_open_action = False

    has_additional_actions = False

    has_launch_action = False

    annotation_urls: list[str] = []

    root = reader.root_object

    # -----------------------------------------
    # JavaScript в /Names
    # -----------------------------------------

    names = resolve_pdf_object(
        root.get(
            "/Names"
        )
    )

    if isinstance(
        names,
        dict,
    ):
        if (
            "/JavaScript"
            in names
        ):
            has_javascript = True

    # -----------------------------------------
    # /OpenAction
    # -----------------------------------------

    open_action = root.get(
        "/OpenAction"
    )

    if open_action is not None:
        has_open_action = True

        (
            action_js,
            action_launch,
            action_urls,
        ) = scan_actions(
            open_action
        )

        has_javascript = (
            has_javascript
            or action_js
        )

        has_launch_action = (
            has_launch_action
            or action_launch
        )

        annotation_urls.extend(
            action_urls
        )

    # -----------------------------------------
    # Catalog /AA
    # -----------------------------------------

    root_additional_actions = (
        resolve_pdf_object(
            root.get(
                "/AA"
            )
        )
    )

    if isinstance(
        root_additional_actions,
        dict,
    ):
        has_additional_actions = True

        for value in (
            root_additional_actions.values()
        ):
            (
                action_js,
                action_launch,
                action_urls,
            ) = scan_actions(
                value
            )

            has_javascript = (
                has_javascript
                or action_js
            )

            has_launch_action = (
                has_launch_action
                or action_launch
            )

            annotation_urls.extend(
                action_urls
            )

    # -----------------------------------------
    # Page actions / annotations
    # -----------------------------------------

    file_attachment_annotations = 0

    for page in reader.pages:

        page_additional_actions = (
            resolve_pdf_object(
                page.get(
                    "/AA"
                )
            )
        )

        if isinstance(
            page_additional_actions,
            dict,
        ):
            has_additional_actions = True

            for value in (
                page_additional_actions
                .values()
            ):
                (
                    action_js,
                    action_launch,
                    action_urls,
                ) = scan_actions(
                    value
                )

                has_javascript = (
                    has_javascript
                    or action_js
                )

                has_launch_action = (
                    has_launch_action
                    or action_launch
                )

                annotation_urls.extend(
                    action_urls
                )

        annotations = (
            page.get(
                "/Annots",
                [],
            )
        )

        annotations = (
            resolve_pdf_object(
                annotations
            )
            or []
        )

        for annotation_reference in (
            annotations
        ):
            annotation = (
                resolve_pdf_object(
                    annotation_reference
                )
            )

            if not isinstance(
                annotation,
                dict,
            ):
                continue

            subtype = str(
                annotation.get(
                    "/Subtype",
                    "",
                )
            )

            if (
                subtype
                == "/FileAttachment"
            ):
                file_attachment_annotations += 1

            action = annotation.get(
                "/A"
            )

            if action is not None:
                (
                    action_js,
                    action_launch,
                    action_urls,
                ) = scan_actions(
                    action
                )

                has_javascript = (
                    has_javascript
                    or action_js
                )

                has_launch_action = (
                    has_launch_action
                    or action_launch
                )

                annotation_urls.extend(
                    action_urls
                )

            additional_actions = (
                resolve_pdf_object(
                    annotation.get(
                        "/AA"
                    )
                )
            )

            if isinstance(
                additional_actions,
                dict,
            ):
                has_additional_actions = True

                for value in (
                    additional_actions
                    .values()
                ):
                    (
                        action_js,
                        action_launch,
                        action_urls,
                    ) = scan_actions(
                        value
                    )

                    has_javascript = (
                        has_javascript
                        or action_js
                    )

                    has_launch_action = (
                        has_launch_action
                        or action_launch
                    )

                    annotation_urls.extend(
                        action_urls
                    )

    # -----------------------------------------
    # Embedded Files
    # -----------------------------------------

    embedded_file_count = 0

    try:
        embedded_file_count = len(
            reader.attachment_list
        )

    except Exception:
        if (
            isinstance(
                names,
                dict,
            )
            and "/EmbeddedFiles"
            in names
        ):
            embedded_file_count = 1

    embedded_file_count = max(
        embedded_file_count,
        file_attachment_annotations,
    )

    # -----------------------------------------
    # URL deduplication
    # -----------------------------------------

    unique_urls: list[str] = []

    seen_urls: set[str] = set()

    for url in annotation_urls:
        prepared = url.strip()

        if (
            not prepared
            or prepared
            in seen_urls
        ):
            continue

        seen_urls.add(
            prepared
        )

        unique_urls.append(
            prepared
        )

    return (
        has_javascript,
        has_open_action,
        has_additional_actions,
        has_launch_action,
        embedded_file_count,
        unique_urls,
    )


def extract_pdf_text(
    reader: PdfReader,
) -> tuple[
    str,
    bool,
    int,
    int,
]:
    """
    Извлекает текст с ограничениями.

    Возвращает:
    - текст;
    - был ли текст усечён;
    - число страниц с текстом;
    - число ошибок извлечения.
    """

    text_parts: list[str] = []

    total_length = 0

    text_truncated = False

    pages_with_text = 0

    extraction_errors = 0

    for page in reader.pages:

        if (
            total_length
            >= MAX_PDF_EXTRACTED_TEXT_CHARS
        ):
            text_truncated = True
            break

        try:
            contents = (
                page.get_contents()
            )

            if contents is not None:
                content_data = (
                    contents.get_data()
                )

                if (
                    len(content_data)
                    > MAX_PDF_PAGE_CONTENT_BYTES
                ):
                    raise PdfParsingError(
                        "Одна из страниц PDF содержит "
                        "слишком большой поток данных "
                        "для безопасного анализа."
                    )

            extracted = (
                page.extract_text()
                or ""
            )

        except PdfParsingError:
            raise

        except Exception:
            extraction_errors += 1
            continue

        extracted = (
            extracted.strip()
        )

        if not extracted:
            continue

        pages_with_text += 1

        remaining = (
            MAX_PDF_EXTRACTED_TEXT_CHARS
            - total_length
        )

        if (
            len(extracted)
            > remaining
        ):
            extracted = (
                extracted[
                    :remaining
                ]
            )

            text_truncated = True

        text_parts.append(
            extracted
        )

        total_length += len(
            extracted
        )

    combined = "\n\n".join(
        text_parts
    ).strip()

    return (
        combined,
        text_truncated,
        pages_with_text,
        extraction_errors,
    )


def parse_pdf_content(
    raw_pdf: bytes,
) -> ParsedPdfContent:
    """
    Разбирает PDF без запуска
    JavaScript, Launch actions
    и embedded files.
    """

    if not raw_pdf:
        raise PdfParsingError(
            "PDF-файл пуст."
        )

    stream = io.BytesIO(
        raw_pdf
    )

    try:
        reader = PdfReader(
            stream,
            strict=False,
        )

    except (
        PdfReadError,
        ValueError,
        TypeError,
    ) as error:
        raise PdfParsingError(
            "Не удалось разобрать PDF."
        ) from error

    try:
        if reader.is_encrypted:
            raise PdfParsingError(
                "Зашифрованные PDF пока "
                "не поддерживаются для "
                "анализа содержимого."
            )

        page_count = len(
            reader.pages
        )

        if (
            page_count
            > MAX_PDF_PAGE_COUNT
        ):
            raise PdfParsingError(
                "PDF содержит слишком много "
                "страниц. Максимум: "
                f"{MAX_PDF_PAGE_COUNT}."
            )

        (
            has_javascript,
            has_open_action,
            has_additional_actions,
            has_launch_action,
            embedded_file_count,
            annotation_urls,
        ) = extract_document_structure(
            reader
        )

        (
            extracted_text,
            text_truncated,
            pages_with_text,
            extraction_errors,
        ) = extract_pdf_text(
            reader
        )

        return ParsedPdfContent(
            page_count=page_count,

            extracted_text=(
                extracted_text
            ),

            extracted_text_length=len(
                extracted_text
            ),

            text_truncated=(
                text_truncated
            ),

            pages_with_text=(
                pages_with_text
            ),

            text_extraction_error_count=(
                extraction_errors
            ),

            has_extractable_text=bool(
                extracted_text.strip()
            ),

            encrypted=False,

            has_javascript=(
                has_javascript
            ),

            has_open_action=(
                has_open_action
            ),

            has_additional_actions=(
                has_additional_actions
            ),

            has_launch_action=(
                has_launch_action
            ),

            embedded_file_count=(
                embedded_file_count
            ),

            annotation_urls=(
                annotation_urls
            ),
        )

    finally:
        try:
            reader.close()

        except Exception:
            pass