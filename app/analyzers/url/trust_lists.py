from __future__ import annotations

import csv

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from app.analyzers.url.schemas import (
    NormalizedUrl,
)


PROJECT_ROOT = Path(__file__).resolve().parents[3]

PUBLIC_WHITELIST_PATH = (
    PROJECT_ROOT
    / "data"
    / "reference"
    / "public_whitelist.csv"
)

CORPORATE_WHITELIST_PATH = (
    PROJECT_ROOT
    / "data"
    / "reference"
    / "corporate_whitelist.csv"
)


@dataclass(frozen=True)
class TrustMatch:
    """
    Внутренний результат совпадения
    с доверенным списком.
    """

    code: str
    title: str
    description: str

    level: str
    source: str

    suggested_adjustment: int


def normalize_list_domain(
    raw_domain: str,
) -> str | None:
    """
    Нормализует домен из доверенного списка.
    """

    prepared = str(raw_domain).strip().lower()
    prepared = prepared.rstrip(".")

    if not prepared:
        return None

    try:
        return (
            prepared
            .encode("idna")
            .decode("ascii")
            .lower()
        )
    except UnicodeError:
        return None


@lru_cache(maxsize=4)
def load_active_domains(
    path_string: str,
) -> frozenset[str]:
    """
    Загружает активные домены из CSV.

    Результат кэшируется, чтобы не читать файл
    при каждом запросе.
    """

    path = Path(path_string)

    if not path.exists():
        return frozenset()

    domains: set[str] = set()

    with path.open(
        mode="r",
        encoding="utf-8-sig",
        newline="",
    ) as file:
        reader = csv.DictReader(file)

        required_columns = {
            "domain",
            "active",
        }

        actual_columns = set(
            reader.fieldnames or []
        )

        if not required_columns.issubset(
            actual_columns
        ):
            raise ValueError(
                f"Файл {path.name} должен содержать "
                "столбцы domain и active."
            )

        for row in reader:
            active_value = str(
                row.get("active", "")
            ).strip().lower()

            if active_value not in {
                "true",
                "1",
                "yes",
            }:
                continue

            domain = normalize_list_domain(
                str(
                    row.get(
                        "domain",
                        "",
                    )
                )
            )

            if domain:
                domains.add(domain)

    return frozenset(domains)


def get_public_domains() -> frozenset[str]:
    """
    Возвращает публичный whitelist.
    """

    return load_active_domains(
        str(PUBLIC_WHITELIST_PATH)
    )


def get_corporate_domains() -> frozenset[str]:
    """
    Возвращает корпоративный whitelist.
    """

    return load_active_domains(
        str(CORPORATE_WHITELIST_PATH)
    )


def clear_trust_list_cache() -> None:
    """
    Очищает кэш после изменения CSV.

    В обычной работе достаточно
    перезапустить сервер.
    """

    load_active_domains.cache_clear()


def find_trust_match(
    url: NormalizedUrl,
) -> TrustMatch | None:
    """
    Ищет зарегистрированный домен
    в доверенных списках.

    Корпоративный список имеет
    более высокий приоритет.
    """

    if url.is_ip:
        return None

    registered_domain = (
        url.registered_domain.lower()
    )

    corporate_domains = (
        get_corporate_domains()
    )

    if registered_domain in corporate_domains:
        return TrustMatch(
            code="URL_CORPORATE_WHITELIST",
            title=(
                "Корпоративный доверенный домен"
            ),
            description=(
                f"Домен {registered_domain} находится "
                "в локальном корпоративном списке. "
                "Это снижает риск, но не отключает "
                "остальные проверки."
            ),
            level="corporate",
            source="corporate_whitelist.csv",
            suggested_adjustment=-20,
        )

    public_domains = get_public_domains()

    if registered_domain in public_domains:
        return TrustMatch(
            code="URL_PUBLIC_WHITELIST",
            title="Известный публичный домен",
            description=(
                f"Домен {registered_domain} находится "
                "в публичном доверенном списке. "
                "Пользовательский контент, пути и "
                "параметры на таком домене всё равно "
                "могут представлять угрозу."
            ),
            level="public",
            source="public_whitelist.csv",
            suggested_adjustment=-10,
        )

    return None