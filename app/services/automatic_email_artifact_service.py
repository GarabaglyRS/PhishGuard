from __future__ import annotations

import hashlib

from hmac import compare_digest
from pathlib import Path
from urllib.parse import (
    unquote,
    urlsplit,
)


PROJECT_ROOT = (
    Path(__file__)
    .resolve()
    .parents[2]
)


DEFAULT_EMAIL_FIXTURES_DIR = (
    PROJECT_ROOT
    / "collector_stub"
    / "fixtures"
    / "email"
)


class AutomaticEmailArtifactError(
    ValueError
):
    """
    Ошибка получения исходного EML
    автоматического события.
    """


def resolve_collector_eml_artifact(
    *,
    ref: str,
    expected_sha256: str | None = None,
    expected_size_bytes: int | None = None,
    fixtures_root: Path | None = None,
) -> bytes:
    """
    Разрешает demo-ссылку вида:

        collector://email/example.eml

    В дипломном прототипе Collector Stub
    и Analysis Module работают на одном
    стенде, поэтому collector:// является
    демонстрационным адаптером.

    В промышленной конфигурации этот слой
    может быть заменён на объектное
    хранилище или иной Artifact Storage.

    Перед использованием проверяются:

    - схема ссылки;
    - тип источника;
    - отсутствие path traversal;
    - расширение .eml;
    - размер, если он передан;
    - SHA-256, если он передан.
    """

    parsed = urlsplit(
        ref
    )

    if (
        parsed.scheme != "collector"
        or parsed.netloc != "email"
    ):
        raise AutomaticEmailArtifactError(
            "Неподдерживаемая ссылка "
            "на EML-артефакт."
        )

    if (
        parsed.query
        or parsed.fragment
    ):
        raise AutomaticEmailArtifactError(
            "Ссылка на EML не должна "
            "содержать query или fragment."
        )

    filename = unquote(
        parsed.path
    ).lstrip("/")

    if not filename:
        raise AutomaticEmailArtifactError(
            "В ссылке отсутствует "
            "имя EML-файла."
        )

    if (
        "/" in filename
        or "\\" in filename
        or Path(filename).name
        != filename
    ):
        raise AutomaticEmailArtifactError(
            "Некорректное имя "
            "EML-артефакта."
        )

    if (
        Path(filename)
        .suffix
        .lower()
        != ".eml"
    ):
        raise AutomaticEmailArtifactError(
            "Автоматический Email pipeline "
            "ожидает EML-артефакт."
        )

    root = (
        fixtures_root
        if fixtures_root is not None
        else DEFAULT_EMAIL_FIXTURES_DIR
    ).resolve()

    artifact_path = (
        root
        / filename
    ).resolve()

    if artifact_path.parent != root:
        raise AutomaticEmailArtifactError(
            "EML-артефакт находится "
            "за пределами разрешённого "
            "хранилища."
        )

    if not artifact_path.is_file():
        raise AutomaticEmailArtifactError(
            "EML-артефакт не найден."
        )

    raw_eml = (
        artifact_path
        .read_bytes()
    )

    if (
        expected_size_bytes
        is not None
        and len(raw_eml)
        != expected_size_bytes
    ):
        raise AutomaticEmailArtifactError(
            "Размер EML-артефакта "
            "не совпадает с данными "
            "Collection Module."
        )

    if expected_sha256 is not None:

        actual_sha256 = (
            hashlib.sha256(
                raw_eml
            )
            .hexdigest()
        )

        if not compare_digest(
            actual_sha256,
            expected_sha256.lower(),
        ):
            raise AutomaticEmailArtifactError(
                "SHA-256 EML-артефакта "
                "не совпадает с данными "
                "Collection Module."
            )

    return raw_eml