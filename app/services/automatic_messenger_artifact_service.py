# from __future__ import annotations

# import hashlib

# from dataclasses import dataclass
# from pathlib import Path
# from urllib.parse import urlsplit


# PROJECT_DIR = (
#     Path(__file__)
#     .resolve()
#     .parents[2]
# )


# MESSENGER_FIXTURE_DIR = (
#     PROJECT_DIR
#     / "collector_stub"
#     / "fixtures"
#     / "messenger"
# ).resolve()


# @dataclass(
#     frozen=True
# )
# class ResolvedMessengerPdfArtifact:
#     raw_pdf: bytes
#     filename: str
#     sha256: str
#     size_bytes: int


# def resolve_messenger_pdf_artifact(
#     *,
#     artifact: dict,
# ) -> ResolvedMessengerPdfArtifact:
#     """
#     Разрешает demo artifact вида:

#         collector://messenger/file.pdf

#     в локальный synthetic fixture.

#     Это адаптер дипломного стенда,
#     а не промышленное файловое хранилище.
#     """

#     if artifact.get("type") != "pdf":
#         raise ValueError(
#             "Ожидался PDF-артефакт Messenger."
#         )

#     raw_ref = str(
#         artifact.get(
#             "ref",
#             "",
#         )
#     ).strip()

#     if not raw_ref:
#         raise ValueError(
#             "Messenger artifact не содержит ref."
#         )

#     parsed = urlsplit(
#         raw_ref
#     )

#     if (
#         parsed.scheme != "collector"
#         or parsed.netloc != "messenger"
#     ):
#         raise ValueError(
#             "Неподдерживаемый Messenger artifact ref."
#         )

#     if (
#         parsed.query
#         or parsed.fragment
#     ):
#         raise ValueError(
#             "Messenger artifact ref не должен "
#             "содержать query или fragment."
#         )

#     path_value = (
#         parsed.path
#         .lstrip("/")
#     )

#     if not path_value:
#         raise ValueError(
#             "Messenger artifact ref "
#             "не содержит имя файла."
#         )

#     supplied_path = Path(
#         path_value
#     )

#     if (
#         supplied_path.is_absolute()
#         or supplied_path.name
#         != path_value
#     ):
#         raise ValueError(
#             "Недопустимый путь "
#             "Messenger artifact."
#         )

#     if (
#         supplied_path.suffix.lower()
#         != ".pdf"
#     ):
#         raise ValueError(
#             "Messenger PDF artifact "
#             "должен иметь расширение .pdf."
#         )

#     candidate = (
#         MESSENGER_FIXTURE_DIR
#         / supplied_path.name
#     ).resolve()

#     if (
#         candidate.parent
#         != MESSENGER_FIXTURE_DIR
#     ):
#         raise ValueError(
#             "Обнаружена попытка "
#             "path traversal."
#         )

#     if not candidate.is_file():
#         raise FileNotFoundError(
#             "Messenger PDF artifact "
#             "не найден."
#         )

#     raw_pdf = (
#         candidate.read_bytes()
#     )

#     actual_sha256 = (
#         hashlib.sha256(
#             raw_pdf
#         ).hexdigest()
#     )

#     actual_size = len(
#         raw_pdf
#     )

#     expected_sha256 = (
#         artifact.get(
#             "sha256"
#         )
#     )

#     if (
#         expected_sha256
#         and actual_sha256.lower()
#         != str(
#             expected_sha256
#         ).lower()
#     ):
#         raise ValueError(
#             "SHA-256 Messenger PDF "
#             "не совпадает."
#         )

#     expected_size = (
#         artifact.get(
#             "size_bytes"
#         )
#     )

#     if (
#         expected_size is not None
#         and actual_size
#         != int(
#             expected_size
#         )
#     ):
#         raise ValueError(
#             "Размер Messenger PDF "
#             "не совпадает."
#         )

#     filename = str(
#         artifact.get(
#             "filename"
#         )
#         or candidate.name
#     )

#     if (
#         Path(filename).name
#         != candidate.name
#     ):
#         raise ValueError(
#             "filename Messenger artifact "
#             "не соответствует ref."
#         )

#     return ResolvedMessengerPdfArtifact(
#         raw_pdf=raw_pdf,
#         filename=candidate.name,
#         sha256=actual_sha256,
#         size_bytes=actual_size,
#     )

from __future__ import annotations

import hashlib

from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit


PROJECT_DIR = (
    Path(__file__)
    .resolve()
    .parents[2]
)


MESSENGER_FIXTURE_DIR = (
    PROJECT_DIR
    / "collector_stub"
    / "fixtures"
    / "messenger"
).resolve()


SUPPORTED_MESSENGER_DOCUMENT_TYPES = {
    "pdf",
    "docx",
    "xlsx",
}


EXPECTED_EXTENSIONS = {
    "pdf": ".pdf",
    "docx": ".docx",
    "xlsx": ".xlsx",
}


@dataclass(
    frozen=True
)
class ResolvedMessengerDocumentArtifact:

    raw_file: bytes

    filename: str

    sha256: str

    size_bytes: int

    detected_type: str


@dataclass(
    frozen=True
)
class ResolvedMessengerPdfArtifact:
    """
    Backward-compatible PDF result.
    """

    raw_pdf: bytes

    filename: str

    sha256: str

    size_bytes: int


def resolve_messenger_document_artifact(
    *,
    artifact: dict,
) -> ResolvedMessengerDocumentArtifact:
    """
    Разрешает demo artifact вида:

        collector://messenger/file.docx

    Поддерживаются:

        PDF
        DOCX
        XLSX

    Resolver проверяет:

    - collector://messenger ref;
    - отсутствие path traversal;
    - declared type;
    - расширение;
    - SHA-256;
    - размер.

    Реальный формат содержимого
    повторно проверит File Inspector
    внутри Fast worker.
    """

    artifact_type = str(
        artifact.get(
            "type",
            "",
        )
    ).strip().lower()

    if (
        artifact_type
        not in SUPPORTED_MESSENGER_DOCUMENT_TYPES
    ):

        raise ValueError(
            "Ожидался поддерживаемый "
            "документ Messenger: "
            "PDF, DOCX или XLSX."
        )

    raw_ref = str(
        artifact.get(
            "ref",
            "",
        )
    ).strip()

    if not raw_ref:

        raise ValueError(
            "Messenger artifact "
            "не содержит ref."
        )

    parsed = urlsplit(
        raw_ref
    )

    if (
        parsed.scheme != "collector"
        or parsed.netloc != "messenger"
    ):

        raise ValueError(
            "Неподдерживаемый "
            "Messenger artifact ref."
        )

    if (
        parsed.query
        or parsed.fragment
    ):

        raise ValueError(
            "Messenger artifact ref "
            "не должен содержать "
            "query или fragment."
        )

    path_value = (
        parsed.path
        .lstrip("/")
    )

    if not path_value:

        raise ValueError(
            "Messenger artifact ref "
            "не содержит имя файла."
        )

    supplied_path = Path(
        path_value
    )

    if (
        supplied_path.is_absolute()
        or supplied_path.name
        != path_value
    ):

        raise ValueError(
            "Недопустимый путь "
            "Messenger artifact."
        )

    expected_extension = (
        EXPECTED_EXTENSIONS[
            artifact_type
        ]
    )

    if (
        supplied_path
        .suffix
        .lower()
        != expected_extension
    ):

        raise ValueError(
            "Расширение Messenger artifact "
            "не соответствует его типу."
        )

    candidate = (
        MESSENGER_FIXTURE_DIR
        / supplied_path.name
    ).resolve()

    if (
        candidate.parent
        != MESSENGER_FIXTURE_DIR
    ):

        raise ValueError(
            "Обнаружена попытка "
            "path traversal."
        )

    if not candidate.is_file():

        raise FileNotFoundError(
            "Messenger document artifact "
            "не найден."
        )

    raw_file = (
        candidate.read_bytes()
    )

    actual_sha256 = (
        hashlib.sha256(
            raw_file
        ).hexdigest()
    )

    actual_size = len(
        raw_file
    )

    expected_sha256 = (
        artifact.get(
            "sha256"
        )
    )

    if (
        expected_sha256

        and actual_sha256.lower()
        != str(
            expected_sha256
        ).lower()
    ):

        raise ValueError(
            "SHA-256 Messenger document "
            "не совпадает."
        )

    expected_size = (
        artifact.get(
            "size_bytes"
        )
    )

    if (
        expected_size is not None

        and actual_size
        != int(
            expected_size
        )
    ):

        raise ValueError(
            "Размер Messenger document "
            "не совпадает."
        )

    filename = str(
        artifact.get(
            "filename"
        )
        or candidate.name
    )

    if (
        Path(
            filename
        ).name
        != candidate.name
    ):

        raise ValueError(
            "filename Messenger artifact "
            "не соответствует ref."
        )

    if (
        Path(
            filename
        )
        .suffix
        .lower()
        != expected_extension
    ):

        raise ValueError(
            "filename Messenger artifact "
            "не соответствует declared type."
        )

    return (
        ResolvedMessengerDocumentArtifact(
            raw_file=(
                raw_file
            ),

            filename=(
                candidate.name
            ),

            sha256=(
                actual_sha256
            ),

            size_bytes=(
                actual_size
            ),

            detected_type=(
                artifact_type
            ),
        )
    )


def resolve_messenger_pdf_artifact(
    *,
    artifact: dict,
) -> ResolvedMessengerPdfArtifact:
    """
    Старый PDF API сохраняем
    для regression и старых callers.
    """

    if (
        artifact.get(
            "type"
        )
        != "pdf"
    ):

        raise ValueError(
            "Ожидался PDF-артефакт "
            "Messenger."
        )

    resolved = (
        resolve_messenger_document_artifact(
            artifact=artifact
        )
    )

    return (
        ResolvedMessengerPdfArtifact(
            raw_pdf=(
                resolved.raw_file
            ),

            filename=(
                resolved.filename
            ),

            sha256=(
                resolved.sha256
            ),

            size_bytes=(
                resolved.size_bytes
            ),
        )
    )