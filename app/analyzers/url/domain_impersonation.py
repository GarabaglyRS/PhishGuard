# ##
# # Мы используем расстояние Дамерау — Левенштейна. 
# # Оно считает минимальное количество изменений, необходимых для превращения одной строки в другую
# ##
# from __future__ import annotations

# import csv
# import re
# import unicodedata

# from dataclasses import dataclass
# from functools import lru_cache
# from pathlib import Path

# from rapidfuzz.distance import DamerauLevenshtein

# from app.analyzers.url.schemas import (
#     Evidence,
#     NormalizedUrl,
# )


# # brand_similarity.py находится по адресу:
# # project/app/analyzers/url/brand_similarity.py
# #
# # parents[3] возвращает корневую папку проекта.
# PROJECT_ROOT = Path(__file__).resolve().parents[3]

# BRANDS_CSV_PATH = (
#     PROJECT_ROOT
#     / "data"
#     / "reference"
#     / "brands.csv"
# )


# # Разделители, которые часто используются
# # в поддельных доменных именах:
# #
# # google-security-login.com
# # paypal_verify.example
# TOKEN_SEPARATOR_PATTERN = re.compile(
#     r"[-_.]+"
# )


# # Удаляем всё, кроме латинских букв и цифр.
# NON_ALPHANUMERIC_PATTERN = re.compile(
#     r"[^a-z0-9]+"
# )


# # Распространённые подмены букв цифрами.
# LEETSPEAK_TRANSLATION = str.maketrans(
#     {
#         "0": "o",
#         "1": "l",
#         "3": "e",
#         "4": "a",
#         "5": "s",
#         "7": "t",
#         "8": "b",
#         "9": "g",
#     }
# )


# @dataclass(frozen=True)
# class BrandRecord:
#     """
#     Одна запись из справочника брендов.
#     """

#     brand: str
#     official_domain: str
#     normalized_brand: str


# def normalize_text(value: str) -> str:
#     """
#     Приводит строку к форме,
#     удобной для сравнения.

#     Пример:
#     Google-Security -> googlesecurity
#     """

#     normalized = unicodedata.normalize(
#         "NFKC",
#         value,
#     )

#     normalized = normalized.lower()

#     return NON_ALPHANUMERIC_PATTERN.sub(
#         "",
#         normalized,
#     )


# def create_leetspeak_skeleton(
#     value: str,
# ) -> str:
#     """
#     Заменяет цифры на похожие буквы.

#     Примеры:
#     g00gle -> google
#     paypa1 -> paypal
#     micr0soft -> microsoft
#     """

#     normalized = normalize_text(value)

#     return normalized.translate(
#         LEETSPEAK_TRANSLATION
#     )


# def normalize_domain(value: str) -> str:
#     """
#     Нормализует домен и преобразует
#     Unicode-домен в Punycode.
#     """

#     prepared = value.strip().lower().rstrip(".")

#     try:
#         return (
#             prepared
#             .encode("idna")
#             .decode("ascii")
#             .lower()
#         )
#     except UnicodeError:
#         return prepared


# @lru_cache(maxsize=1)
# def load_brand_records() -> tuple[BrandRecord, ...]:
#     """
#     Загружает список брендов из CSV.

#     Результат кэшируется, чтобы файл не читался
#     при каждой проверке URL.
#     """

#     if not BRANDS_CSV_PATH.exists():
#         return tuple()

#     records: list[BrandRecord] = []
#     seen_records: set[tuple[str, str]] = set()

#     with BRANDS_CSV_PATH.open(
#         mode="r",
#         encoding="utf-8-sig",
#         newline="",
#     ) as file:
#         reader = csv.DictReader(file)

#         required_columns = {
#             "brand",
#             "official_domain",
#         }

#         actual_columns = set(
#             reader.fieldnames or []
#         )

#         if not required_columns.issubset(
#             actual_columns
#         ):
#             raise ValueError(
#                 "Файл brands.csv должен содержать "
#                 "столбцы brand и official_domain."
#             )

#         for row in reader:
#             brand = str(
#                 row.get("brand", "")
#             ).strip().lower()

#             official_domain = normalize_domain(
#                 str(
#                     row.get(
#                         "official_domain",
#                         "",
#                     )
#                 )
#             )

#             normalized_brand = normalize_text(
#                 brand
#             )

#             if (
#                 not brand
#                 or not official_domain
#                 or not normalized_brand
#             ):
#                 continue

#             record_key = (
#                 normalized_brand,
#                 official_domain,
#             )

#             if record_key in seen_records:
#                 continue

#             seen_records.add(record_key)

#             records.append(
#                 BrandRecord(
#                     brand=brand,
#                     official_domain=official_domain,
#                     normalized_brand=normalized_brand,
#                 )
#             )

#     return tuple(records)


# def get_registered_domain_label(
#     registered_domain: str,
# ) -> str:
#     """
#     Возвращает основную часть зарегистрированного домена.

#     google.com -> google
#     paypal.co.uk -> paypal
#     """

#     return registered_domain.split(
#         ".",
#         maxsplit=1,
#     )[0]


# def create_brand_evidence(
#     *,
#     code: str,
#     title: str,
#     description: str,
#     score: int,
# ) -> Evidence:
#     """
#     Создаёт унифицированный признак
#     имитации известного бренда.
#     """

#     return Evidence(
#         code=code,
#         title=title,
#         description=description,
#         score=score,
#         severity="high",
#     )


# def evaluate_brand_similarity(
#     url: NormalizedUrl,
# ) -> list[Evidence]:
#     """
#     Проверяет домен на имитацию известных брендов.

#     Проверяются:
#     - подмена букв цифрами;
#     - опечатки;
#     - перестановки символов;
#     - бренд внутри составного домена;
#     - официальный домен внутри поддомена;
#     - точное имя бренда под другим доменом.
#     """

#     if url.is_ip:
#         return []

#     brand_records = load_brand_records()

#     if not brand_records:
#         return []

#     registered_domain = (
#         url.registered_domain.lower()
#     )

#     hostname = url.hostname.lower()

#     official_domains = {
#         record.official_domain
#         for record in brand_records
#     }

#     # Официальный домен не должен считаться
#     # имитацией самого себя.
#     if registered_domain in official_domains:
#         return []

#     domain_label = get_registered_domain_label(
#         registered_domain
#     )

#     normalized_label = normalize_text(
#         domain_label
#     )

#     if not normalized_label:
#         return []

#     leetspeak_label = create_leetspeak_skeleton(
#         domain_label
#     )

#     domain_tokens = {
#         normalize_text(token)
#         for token in TOKEN_SEPARATOR_PATTERN.split(
#             domain_label
#         )
#         if normalize_text(token)
#     }

#     best_evidence: Evidence | None = None

#     def consider(
#         evidence: Evidence,
#     ) -> None:
#         """
#         Оставляет наиболее значимый
#         найденный признак.
#         """

#         nonlocal best_evidence

#         if (
#             best_evidence is None
#             or evidence.score > best_evidence.score
#         ):
#             best_evidence = evidence

#     for record in brand_records:
#         brand = record.normalized_brand
#         official_domain = record.official_domain

#         # Пример:
#         # google.com.phishing.example
#         #
#         # Визуально пользователь сначала видит
#         # google.com, но настоящий основной домен —
#         # example.
#         hostname_with_boundaries = (
#             f".{hostname}."
#         )

#         official_with_boundaries = (
#             f".{official_domain}."
#         )

#         if (
#             official_with_boundaries
#             in hostname_with_boundaries
#         ):
#             consider(
#                 create_brand_evidence(
#                     code=(
#                         "URL_BRAND_IN_SUBDOMAIN"
#                     ),
#                     title=(
#                         "Официальный домен "
#                         "использован как поддомен"
#                     ),
#                     description=(
#                         f"В адресе присутствует "
#                         f"{official_domain}, но "
#                         f"зарегистрированный домен — "
#                         f"{registered_domain}. "
#                         "Это может маскировать настоящий "
#                         "адрес сайта."
#                     ),
#                     score=50,
#                 )
#             )

#         # Пример:
#         # google.net
#         #
#         # Название полностью совпадает,
#         # но домен не входит в список официальных.
#         if normalized_label == brand:
#             consider(
#                 create_brand_evidence(
#                     code=(
#                         "URL_BRAND_EXACT_NAME"
#                     ),
#                     title=(
#                         "Название совпадает "
#                         "с известным брендом"
#                     ),
#                     description=(
#                         f"Домен использует название "
#                         f"бренда {record.brand}, но "
#                         f"не совпадает с официальным "
#                         f"доменом {official_domain}."
#                     ),
#                     score=40,
#                 )
#             )

#         # Пример:
#         # g00gle.com
#         # paypa1.com
#         if (
#             leetspeak_label == brand
#             and normalized_label != brand
#         ):
#             consider(
#                 create_brand_evidence(
#                     code=(
#                         "URL_BRAND_LEETSPEAK"
#                     ),
#                     title=(
#                         "Буквы бренда заменены цифрами"
#                     ),
#                     description=(
#                         f"Имя {domain_label} похоже "
#                         f"на бренд {record.brand}. "
#                         "После замены визуально похожих "
#                         "цифр получается название бренда."
#                     ),
#                     score=45,
#                 )
#             )

#         # Пример:
#         # google-security-login.com
#         # paypal-verification.example
#         if brand in domain_tokens:
#             consider(
#                 create_brand_evidence(
#                     code=(
#                         "URL_BRAND_TOKEN"
#                     ),
#                     title=(
#                         "Название бренда включено "
#                         "в состав домена"
#                     ),
#                     description=(
#                         f"В доменном имени используется "
#                         f"название бренда {record.brand}, "
#                         f"но основной домен не является "
#                         f"официальным доменом "
#                         f"{official_domain}."
#                     ),
#                     score=35,
#                 )
#             )

#         # Для коротких названий вроде vk
#         # расстояние редактирования не используем:
#         # оно давало бы слишком много ложных совпадений.
#         if (
#             len(brand) < 5
#             or len(normalized_label) < 5
#         ):
#             continue

#         distance = (
#             DamerauLevenshtein.distance(
#                 normalized_label,
#                 brand,
#             )
#         )

#         # Одна операция:
#         # - замена;
#         # - удаление;
#         # - добавление;
#         # - перестановка соседних символов.
#         #
#         # paypai -> paypal
#         # googel -> google
#         # gogle  -> google
#         if distance == 1:
#             consider(
#                 create_brand_evidence(
#                     code=(
#                         "URL_BRAND_TYPO"
#                     ),
#                     title=(
#                         "Домен отличается от бренда "
#                         "на один символ"
#                     ),
#                     description=(
#                         f"Имя {domain_label} очень похоже "
#                         f"на бренд {record.brand}. "
#                         "Расстояние редактирования: 1."
#                     ),
#                     score=40,
#                 )
#             )

#         # Для более длинных брендов допускаем
#         # две операции, но даём меньший балл.
#         elif (
#             distance == 2
#             and len(brand) >= 7
#         ):
#             consider(
#                 create_brand_evidence(
#                     code=(
#                         "URL_BRAND_SIMILAR_NAME"
#                     ),
#                     title=(
#                         "Домен похож на известный бренд"
#                     ),
#                     description=(
#                         f"Имя {domain_label} похоже "
#                         f"на бренд {record.brand}. "
#                         "Расстояние редактирования: 2."
#                     ),
#                     score=30,
#                 )
#             )

#     if best_evidence is None:
#         return []

#     return [best_evidence]

from __future__ import annotations

import csv
import re
import unicodedata

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from rapidfuzz.distance import (
    DamerauLevenshtein,
)

from app.analyzers.url.schemas import (
    Evidence,
    NormalizedUrl,
)
from app.analyzers.url.trust_lists import (
    get_corporate_domains,
    get_public_domains,
)


PROJECT_ROOT = Path(__file__).resolve().parents[3]

BRANDS_CSV_PATH = (
    PROJECT_ROOT
    / "data"
    / "reference"
    / "brands.csv"
)


TOKEN_SEPARATOR_PATTERN = re.compile(
    r"[-_.]+"
)

NON_ALPHANUMERIC_PATTERN = re.compile(
    r"[^a-z0-9]+"
)


CONFUSABLE_TRANSLATION = str.maketrans(
    {
        # Цифры
        "0": "o",
        "1": "l",
        "3": "e",
        "4": "a",
        "5": "s",
        "7": "t",
        "8": "b",
        "9": "g",

        # Кириллица
        "а": "a",
        "е": "e",
        "о": "o",
        "р": "p",
        "с": "c",
        "у": "y",
        "х": "x",
        "і": "i",
        "ј": "j",
        "ѕ": "s",
        "к": "k",
        "м": "m",
        "т": "t",
        "в": "b",

        # Греческие символы
        "α": "a",
        "β": "b",
        "ε": "e",
        "ι": "i",
        "κ": "k",
        "ο": "o",
        "ρ": "p",
        "τ": "t",
        "υ": "y",
        "χ": "x",
        "ν": "v",
    }
)


@dataclass(frozen=True)
class ProtectedDomain:
    """
    Один защищаемый домен.

    Источниками могут быть:
    - brands.csv;
    - public_whitelist.csv;
    - corporate_whitelist.csv.
    """

    domain: str
    aliases: tuple[str, ...]
    sources: tuple[str, ...]
    display_names: tuple[str, ...]


def normalize_domain(
    value: str,
) -> str:
    prepared = (
        str(value)
        .strip()
        .lower()
        .rstrip(".")
    )

    try:
        return (
            prepared
            .encode("idna")
            .decode("ascii")
            .lower()
        )
    except UnicodeError:
        return prepared


def normalize_alias(
    value: str,
) -> str:
    normalized = unicodedata.normalize(
        "NFKC",
        value,
    ).casefold()

    return NON_ALPHANUMERIC_PATTERN.sub(
        "",
        normalized,
    )


def create_confusable_skeleton(
    value: str,
) -> str:
    """
    Приводит визуально похожие символы
    к единой латинской форме.

    faceb00k -> facebook
    fаcebook -> facebook
    """

    normalized = unicodedata.normalize(
        "NFKC",
        value,
    ).casefold()

    translated = normalized.translate(
        CONFUSABLE_TRANSLATION
    )

    return NON_ALPHANUMERIC_PATTERN.sub(
        "",
        translated,
    )


def get_domain_label(
    domain: str,
) -> str:
    return domain.split(
        ".",
        maxsplit=1,
    )[0]


@lru_cache(maxsize=1)
def load_protected_domains(
) -> tuple[ProtectedDomain, ...]:
    """
    Объединяет бренды и whitelist.

    Точное совпадение используется для доверия
    в trust_lists.py.

    Приближённое совпадение используется только
    для обнаружения подделки.
    """

    merged: dict[
        str,
        dict[str, set[str]],
    ] = {}

    def add_record(
        *,
        domain: str,
        alias: str,
        source: str,
        display_name: str,
    ) -> None:
        normalized_domain = normalize_domain(
            domain
        )

        normalized_alias = normalize_alias(
            alias
        )

        if (
            not normalized_domain
            or not normalized_alias
        ):
            return

        entry = merged.setdefault(
            normalized_domain,
            {
                "aliases": set(),
                "sources": set(),
                "display_names": set(),
            },
        )

        entry["aliases"].add(
            normalized_alias
        )

        entry["aliases"].add(
            normalize_alias(
                get_domain_label(
                    normalized_domain
                )
            )
        )

        entry["sources"].add(
            source
        )

        entry["display_names"].add(
            display_name
        )

    if BRANDS_CSV_PATH.exists():
        with BRANDS_CSV_PATH.open(
            mode="r",
            encoding="utf-8-sig",
            newline="",
        ) as file:
            reader = csv.DictReader(
                file
            )

            for row in reader:
                brand = str(
                    row.get(
                        "brand",
                        "",
                    )
                ).strip()

                official_domain = str(
                    row.get(
                        "official_domain",
                        "",
                    )
                ).strip()

                if brand and official_domain:
                    add_record(
                        domain=official_domain,
                        alias=brand,
                        source="brand",
                        display_name=brand,
                    )

    for domain in get_public_domains():
        add_record(
            domain=domain,
            alias=get_domain_label(
                domain
            ),
            source="public_whitelist",
            display_name=domain,
        )

    for domain in get_corporate_domains():
        add_record(
            domain=domain,
            alias=get_domain_label(
                domain
            ),
            source="corporate_whitelist",
            display_name=domain,
        )

    records = [
        ProtectedDomain(
            domain=domain,
            aliases=tuple(
                sorted(data["aliases"])
            ),
            sources=tuple(
                sorted(data["sources"])
            ),
            display_names=tuple(
                sorted(
                    data["display_names"]
                )
            ),
        )
        for domain, data in merged.items()
    ]

    return tuple(
        sorted(
            records,
            key=lambda item: item.domain,
        )
    )


def clear_protected_domain_cache() -> None:
    load_protected_domains.cache_clear()


def create_evidence(
    *,
    record: ProtectedDomain,
    suffix: str,
    title: str,
    description: str,
    score: int,
) -> Evidence:
    """
    Для брендов сохраняем старые коды URL_BRAND_*.

    Для доменов только из whitelist используем
    URL_PROTECTED_DOMAIN_*.
    """

    if "brand" in record.sources:
        prefix = "URL_BRAND"
    else:
        prefix = (
            "URL_PROTECTED_DOMAIN"
        )

    source_description = ", ".join(
        record.sources
    )

    return Evidence(
        code=f"{prefix}_{suffix}",
        title=title,
        description=(
            description
            + " Источники защищаемого домена: "
            + source_description
            + "."
        ),
        score=score,
        severity="high",
    )


def evaluate_domain_impersonation(
    url: NormalizedUrl,
) -> list[Evidence]:
    """
    Ищет подделку брендов
    и доверенных доменов.
    """

    if url.is_ip:
        return []

    protected_domains = (
        load_protected_domains()
    )

    if not protected_domains:
        return []

    registered_domain = (
        url.registered_domain.lower()
    )

    # Точное совпадение — не подделка.
    # Его отдельно обработает whitelist.
    protected_exact_domains = {
        record.domain
        for record in protected_domains
    }

    if (
        registered_domain
        in protected_exact_domains
    ):
        return []

    ascii_label = get_domain_label(
        registered_domain
    )

    unicode_label = get_domain_label(
        url.unicode_registered_domain
    )

    normalized_ascii_label = (
        normalize_alias(
            ascii_label
        )
    )

    candidate_skeleton = (
        create_confusable_skeleton(
            unicode_label
        )
    )

    candidate_tokens = {
        normalize_alias(token)
        for token
        in TOKEN_SEPARATOR_PATTERN.split(
            ascii_label
        )
        if normalize_alias(token)
    }

    candidate_has_digits = any(
        character.isdigit()
        for character in unicode_label
    )

    candidate_has_unicode = any(
        ord(character) > 127
        for character in unicode_label
    )

    hostname_with_boundaries = (
        f".{url.hostname.lower()}."
    )

    best_evidence: Evidence | None = None

    def consider(
        evidence: Evidence,
    ) -> None:
        nonlocal best_evidence

        if (
            best_evidence is None
            or evidence.score
            > best_evidence.score
        ):
            best_evidence = evidence

    for record in protected_domains:
        protected_with_boundaries = (
            f".{record.domain}."
        )

        if (
            protected_with_boundaries
            in hostname_with_boundaries
        ):
            consider(
                create_evidence(
                    record=record,
                    suffix="IN_SUBDOMAIN",
                    title=(
                        "Доверенный домен "
                        "использован как поддомен"
                    ),
                    description=(
                        f"В адресе присутствует "
                        f"{record.domain}, но "
                        f"зарегистрированный домен — "
                        f"{registered_domain}. "
                        "Это может скрывать настоящий "
                        "адрес сайта."
                    ),
                    score=50,
                )
            )

        for alias in record.aliases:
            if not alias:
                continue

            protected_skeleton = (
                create_confusable_skeleton(
                    alias
                )
            )

            # google.net вместо google.com
            if (
                normalized_ascii_label
                == alias
            ):
                consider(
                    create_evidence(
                        record=record,
                        suffix="EXACT_NAME",
                        title=(
                            "Название совпадает "
                            "с защищаемым доменом"
                        ),
                        description=(
                            f"Используется название "
                            f"{alias}, но адрес не "
                            f"совпадает с доверенным "
                            f"доменом {record.domain}."
                        ),
                        score=40,
                    )
                )

            # g00gle.com или fаcebook.com
            if (
                candidate_skeleton
                == protected_skeleton
                and normalized_ascii_label
                != alias
            ):
                if candidate_has_digits:
                    suffix = "LEETSPEAK"

                    title = (
                        "Буквы заменены цифрами"
                    )

                    explanation = (
                        f"Имя {unicode_label} "
                        f"визуально имитирует "
                        f"{record.domain} с помощью "
                        f"цифр вместо букв."
                    )

                elif candidate_has_unicode:
                    suffix = "HOMOGLYPH"

                    title = (
                        "Использованы похожие "
                        "Unicode-символы"
                    )

                    explanation = (
                        f"Имя {unicode_label} "
                        f"визуально похоже на "
                        f"{record.domain}, но содержит "
                        f"символы другого алфавита."
                    )

                else:
                    suffix = "LOOKALIKE"

                    title = (
                        "Домен визуально похож "
                        "на доверенный"
                    )

                    explanation = (
                        f"Имя {unicode_label} "
                        f"похоже на "
                        f"{record.domain}."
                    )

                consider(
                    create_evidence(
                        record=record,
                        suffix=suffix,
                        title=title,
                        description=(
                            explanation
                        ),
                        score=45,
                    )
                )

            if alias in candidate_tokens:
                consider(
                    create_evidence(
                        record=record,
                        suffix="TOKEN",
                        title=(
                            "Название защищаемого "
                            "домена включено в адрес"
                        ),
                        description=(
                            f"В доменном имени "
                            f"используется название "
                            f"{alias}, но основной "
                            f"домен не совпадает с "
                            f"{record.domain}."
                        ),
                        score=35,
                    )
                )

            if (
                len(alias) < 5
                or len(
                    normalized_ascii_label
                ) < 5
            ):
                continue

            if abs(
                len(normalized_ascii_label)
                - len(alias)
            ) > 2:
                continue

            distance = (
                DamerauLevenshtein.distance(
                    normalized_ascii_label,
                    alias,
                )
            )

            if distance == 1:
                consider(
                    create_evidence(
                        record=record,
                        suffix="TYPO",
                        title=(
                            "Домен отличается "
                            "на один символ"
                        ),
                        description=(
                            f"Имя {ascii_label} "
                            f"очень похоже на "
                            f"{record.domain}. "
                            f"Расстояние "
                            f"редактирования: 1."
                        ),
                        score=40,
                    )
                )

            elif (
                distance == 2
                and len(alias) >= 7
            ):
                consider(
                    create_evidence(
                        record=record,
                        suffix="SIMILAR_NAME",
                        title=(
                            "Домен похож "
                            "на защищаемый"
                        ),
                        description=(
                            f"Имя {ascii_label} "
                            f"похоже на "
                            f"{record.domain}. "
                            f"Расстояние "
                            f"редактирования: 2."
                        ),
                        score=30,
                    )
                )

    if best_evidence is None:
        return []

    return [best_evidence]