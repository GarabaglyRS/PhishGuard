from __future__ import annotations

import io
import re
import zipfile

from xml.etree import ElementTree

from app.analyzers.file.ooxml_schemas import (
    ParsedOoxmlContent,
)


MAX_XML_ENTRY_BYTES = (
    12
    * 1024
    * 1024
)

MAX_EXTRACTED_TEXT_CHARS = 60_000

MAX_COLLECTED_URLS = 50


HTTP_URL_PATTERN = re.compile(
    r"https?://[^\s<>\"'\]\[()]+",
    flags=re.IGNORECASE,
)


class OoxmlParsingError(ValueError):
    """
    Ошибка безопасного статического
    разбора OOXML.
    """


def _local_name(
    tag: str,
) -> str:
    return (
        tag.rsplit(
            "}",
            maxsplit=1,
        )[-1]
    )


def _read_entry(
    archive: zipfile.ZipFile,
    name: str,
) -> bytes | None:

    try:
        info = archive.getinfo(
            name
        )

    except KeyError:
        return None

    if (
        info.file_size
        > MAX_XML_ENTRY_BYTES
    ):
        raise OoxmlParsingError(
            "XML-компонент OOXML превышает "
            "безопасный лимит."
        )

    return archive.read(
        info
    )


def _parse_xml(
    raw_xml: bytes,
):
    try:
        return ElementTree.fromstring(
            raw_xml
        )

    except ElementTree.ParseError as error:
        raise OoxmlParsingError(
            "Повреждён XML-компонент OOXML."
        ) from error


def _append_limited_text(
    parts: list[str],
    value: str | None,
    *,
    current_length: int,
) -> tuple[
    int,
    bool,
]:

    prepared = (
        str(
            value
            or ""
        )
        .replace(
            "\x00",
            " ",
        )
        .strip()
    )

    if not prepared:
        return (
            current_length,
            False,
        )

    remaining = (
        MAX_EXTRACTED_TEXT_CHARS
        - current_length
    )

    if remaining <= 0:
        return (
            current_length,
            True,
        )

    if len(prepared) > remaining:

        parts.append(
            prepared[
                :remaining
            ]
        )

        return (
            MAX_EXTRACTED_TEXT_CHARS,
            True,
        )

    parts.append(
        prepared
    )

    return (
        current_length
        + len(prepared),
        False,
    )


def _collect_relationships(
    archive: zipfile.ZipFile,
) -> tuple[
    list[str],
    int,
    int,
]:
    """
    Возвращает:

    - HTTP/HTTPS external targets;
    - число всех external relationships;
    - число external relationships,
      которые не являются HTTP/HTTPS.
    """

    urls: list[str] = []

    seen_urls: set[str] = set()

    external_count = 0
    external_non_http_count = 0

    for info in archive.infolist():

        normalized = (
            info.filename
            .replace(
                "\\",
                "/",
            )
        )

        if not normalized.endswith(
            ".rels"
        ):
            continue

        if (
            info.file_size
            > MAX_XML_ENTRY_BYTES
        ):
            raise OoxmlParsingError(
                "Relationships XML превышает "
                "безопасный лимит."
            )

        root = _parse_xml(
            archive.read(
                info
            )
        )

        for element in root.iter():

            if (
                _local_name(
                    element.tag
                )
                != "Relationship"
            ):
                continue

            target_mode = str(
                element.attrib.get(
                    "TargetMode",
                    "",
                )
            ).lower()

            if (
                target_mode
                != "external"
            ):
                continue

            external_count += 1

            target = str(
                element.attrib.get(
                    "Target",
                    "",
                )
            ).strip()

            if re.match(
                r"^https?://",
                target,
                flags=re.IGNORECASE,
            ):

                if (
                    target
                    and target
                    not in seen_urls
                    and len(
                        urls
                    )
                    < MAX_COLLECTED_URLS
                ):
                    seen_urls.add(
                        target
                    )

                    urls.append(
                        target
                    )

            else:
                external_non_http_count += 1

    return (
        urls,
        external_count,
        external_non_http_count,
    )


def _extract_docx_text(
    archive: zipfile.ZipFile,
) -> tuple[
    str,
    bool,
]:

    candidate_names = [
        "word/document.xml",
        "word/footnotes.xml",
        "word/endnotes.xml",
    ]

    candidate_names.extend(
        info.filename
        for info
        in archive.infolist()
        if re.fullmatch(
            r"word/(header|footer)\d+\.xml",
            info.filename,
        )
    )

    parts: list[str] = []

    current_length = 0
    truncated = False

    for name in candidate_names:

        raw_xml = _read_entry(
            archive,
            name,
        )

        if raw_xml is None:
            continue

        root = _parse_xml(
            raw_xml
        )

        for element in root.iter():

            if (
                _local_name(
                    element.tag
                )
                != "t"
            ):
                continue

            (
                current_length,
                was_truncated,
            ) = _append_limited_text(
                parts,
                element.text,
                current_length=(
                    current_length
                ),
            )

            truncated = (
                truncated
                or was_truncated
            )

            if truncated:
                break

        if truncated:
            break

    return (
        "\n".join(
            parts
        ).strip(),
        truncated,
    )


def _read_shared_strings(
    archive: zipfile.ZipFile,
) -> list[str]:

    raw_xml = _read_entry(
        archive,
        "xl/sharedStrings.xml",
    )

    if raw_xml is None:
        return []

    root = _parse_xml(
        raw_xml
    )

    results: list[str] = []

    for item in root:

        if (
            _local_name(
                item.tag
            )
            != "si"
        ):
            continue

        text_parts = [
            str(
                element.text
                or ""
            )
            for element
            in item.iter()
            if (
                _local_name(
                    element.tag
                )
                == "t"
            )
        ]

        results.append(
            "".join(
                text_parts
            )
        )

    return results


def _extract_xlsx_text(
    archive: zipfile.ZipFile,
) -> tuple[
    str,
    bool,
]:

    shared_strings = (
        _read_shared_strings(
            archive
        )
    )

    worksheet_names = sorted(
        info.filename
        for info
        in archive.infolist()
        if re.fullmatch(
            r"xl/worksheets/sheet\d+\.xml",
            info.filename,
        )
    )

    parts: list[str] = []

    current_length = 0
    truncated = False

    for name in worksheet_names:

        raw_xml = _read_entry(
            archive,
            name,
        )

        if raw_xml is None:
            continue

        root = _parse_xml(
            raw_xml
        )

        for cell in root.iter():

            if (
                _local_name(
                    cell.tag
                )
                != "c"
            ):
                continue

            cell_type = (
                str(
                    cell.attrib.get(
                        "t",
                        "",
                    )
                )
            )

            value = None

            formula = None

            inline_parts: list[str] = []

            for child in cell.iter():

                local = _local_name(
                    child.tag
                )

                if local == "v":
                    value = child.text

                elif local == "f":
                    formula = child.text

                elif (
                    local == "t"
                    and cell_type
                    == "inlineStr"
                ):
                    inline_parts.append(
                        str(
                            child.text
                            or ""
                        )
                    )

            text_value = ""

            if (
                cell_type == "s"
                and value is not None
            ):
                try:
                    index = int(
                        value
                    )

                except ValueError:
                    index = -1

                if (
                    0
                    <= index
                    < len(
                        shared_strings
                    )
                ):
                    text_value = (
                        shared_strings[
                            index
                        ]
                    )

            elif (
                cell_type == "inlineStr"
            ):
                text_value = "".join(
                    inline_parts
                )

            elif (
                cell_type == "str"
                and value is not None
            ):
                text_value = str(
                    value
                )

            if text_value:

                (
                    current_length,
                    was_truncated,
                ) = _append_limited_text(
                    parts,
                    text_value,
                    current_length=(
                        current_length
                    ),
                )

                truncated = (
                    truncated
                    or was_truncated
                )

            # Formula text is useful for static
            # detection of e.g. HYPERLINK(...).
            if (
                not truncated
                and formula
            ):
                (
                    current_length,
                    was_truncated,
                ) = _append_limited_text(
                    parts,
                    formula,
                    current_length=(
                        current_length
                    ),
                )

                truncated = (
                    truncated
                    or was_truncated
                )

            if truncated:
                break

        if truncated:
            break

    return (
        "\n".join(
            parts
        ).strip(),
        truncated,
    )


def _count_hidden_sheets(
    archive: zipfile.ZipFile,
) -> int:

    raw_xml = _read_entry(
        archive,
        "xl/workbook.xml",
    )

    if raw_xml is None:
        return 0

    root = _parse_xml(
        raw_xml
    )

    count = 0

    for element in root.iter():

        if (
            _local_name(
                element.tag
            )
            != "sheet"
        ):
            continue

        state = str(
            element.attrib.get(
                "state",
                "visible",
            )
        ).lower()

        if state in {
            "hidden",
            "veryhidden",
        }:
            count += 1

    return count


def _collect_urls_from_text(
    text: str,
) -> list[str]:

    results: list[str] = []

    seen: set[str] = set()

    for match in (
        HTTP_URL_PATTERN
        .finditer(
            text
        )
    ):

        url = (
            match
            .group(0)
            .rstrip(
                ".,;:!?"
            )
        )

        if (
            not url
            or url in seen
        ):
            continue

        seen.add(
            url
        )

        results.append(
            url
        )

        if (
            len(
                results
            )
            >= MAX_COLLECTED_URLS
        ):
            break

    return results


def parse_ooxml_content(
    *,
    raw_file: bytes,
    document_type: str,
) -> ParsedOoxmlContent:
    """
    Safe static parser для DOCX/XLSX.

    Ничего не извлекается на диск.
    Макросы/формулы/OLE не исполняются.
    """

    if document_type not in {
        "docx",
        "xlsx",
    }:
        raise OoxmlParsingError(
            "OOXML parser поддерживает "
            "только DOCX и XLSX."
        )

    try:
        archive = zipfile.ZipFile(
            io.BytesIO(
                raw_file
            ),
            mode="r",
        )

    except zipfile.BadZipFile as error:
        raise OoxmlParsingError(
            "Повреждён OOXML ZIP-контейнер."
        ) from error

    with archive:

        (
            relationship_urls,
            external_relationship_count,
            external_non_http_count,
        ) = _collect_relationships(
            archive
        )

        embedded_object_count = sum(
            1
            for info
            in archive.infolist()
            if (
                info.filename
                .replace(
                    "\\",
                    "/",
                )
                .lower()
                .startswith(
                    (
                        "word/embeddings/",
                        "xl/embeddings/",
                    )
                )
            )
        )

        if document_type == "docx":

            (
                extracted_text,
                text_truncated,
            ) = _extract_docx_text(
                archive
            )

            hidden_sheet_count = 0
            external_link_count = 0

        else:

            (
                extracted_text,
                text_truncated,
            ) = _extract_xlsx_text(
                archive
            )

            hidden_sheet_count = (
                _count_hidden_sheets(
                    archive
                )
            )

            external_link_count = sum(
                1
                for info
                in archive.infolist()
                if (
                    info.filename
                    .replace(
                        "\\",
                        "/",
                    )
                    .lower()
                    .startswith(
                        "xl/externallinks/"
                    )
                    and not info.is_dir()
                )
            )

        text_urls = (
            _collect_urls_from_text(
                extracted_text
            )
        )

        urls: list[str] = []

        seen_urls: set[str] = set()

        for url in [
            *relationship_urls,
            *text_urls,
        ]:

            if (
                url in seen_urls
                or len(
                    urls
                )
                >= MAX_COLLECTED_URLS
            ):
                continue

            seen_urls.add(
                url
            )

            urls.append(
                url
            )

        return ParsedOoxmlContent(
            document_type=(
                document_type
            ),

            extracted_text=(
                extracted_text
            ),

            extracted_text_length=len(
                extracted_text
            ),

            text_truncated=(
                text_truncated
            ),

            has_extractable_text=bool(
                extracted_text.strip()
            ),

            external_relationship_count=(
                external_relationship_count
            ),

            external_non_http_relationship_count=(
                external_non_http_count
            ),

            embedded_object_count=(
                embedded_object_count
            ),

            hidden_sheet_count=(
                hidden_sheet_count
            ),

            external_link_count=(
                external_link_count
            ),

            urls=urls,
        )
