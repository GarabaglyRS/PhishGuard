from __future__ import annotations

import csv

from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]

RAW_WHITELIST_PATH = (
    PROJECT_ROOT
    / "data"
    / "raw"
    / "whitelist.csv"
)

PROCESSED_WHITELIST_PATH = (
    PROJECT_ROOT
    / "data"
    / "reference"
    / "public_whitelist.csv"
)

SUPPORTED_ENCODINGS = (
    "utf-8-sig",
    "utf-8",
    "cp1251",
)


def normalize_domain(
    raw_domain: str,
) -> str | None:
    """
    Проверяет и нормализует доменное имя.

    Функция:
    - удаляет пробелы;
    - приводит домен к нижнему регистру;
    - удаляет точку в конце;
    - преобразует Unicode-домен в Punycode;
    - отклоняет URL, пути, порты и email.
    """

    prepared = str(raw_domain).strip().lower()
    prepared = prepared.rstrip(".")

    if not prepared:
        return None

    forbidden_parts = (
        "://",
        "/",
        "\\",
        "@",
        ":",
        " ",
    )

    if any(
        part in prepared
        for part in forbidden_parts
    ):
        return None

    try:
        ascii_domain = (
            prepared
            .encode("idna")
            .decode("ascii")
            .lower()
        )
    except UnicodeError:
        return None

    if len(ascii_domain) > 253:
        return None

    labels = ascii_domain.split(".")

    if len(labels) < 2:
        return None

    for label in labels:
        if not label:
            return None

        if len(label) > 63:
            return None

        if label.startswith("-"):
            return None

        if label.endswith("-"):
            return None

        if not all(
            character.isalnum()
            or character == "-"
            for character in label
        ):
            return None

    return ascii_domain


def read_raw_whitelist(
    path: Path,
) -> tuple[list[dict[str, str]], str]:
    """
    Читает исходный CSV.

    Старый whitelist сохранён в кодировке Windows,
    поэтому пробуем несколько кодировок.
    """

    last_error: Exception | None = None

    for encoding in SUPPORTED_ENCODINGS:
        try:
            with path.open(
                mode="r",
                encoding=encoding,
                newline="",
            ) as file:
                reader = csv.DictReader(file)

                if (
                    reader.fieldnames is None
                    or "domain" not in reader.fieldnames
                ):
                    raise ValueError(
                        "Исходный whitelist.csv должен "
                        "содержать столбец domain."
                    )

                rows = list(reader)

            return rows, encoding

        except UnicodeDecodeError as error:
            last_error = error

    raise UnicodeError(
        "Не удалось определить кодировку whitelist.csv."
    ) from last_error


def prepare_whitelist() -> None:
    """
    Очищает whitelist и сохраняет
    нормализованную UTF-8 версию.
    """

    if not RAW_WHITELIST_PATH.exists():
        raise FileNotFoundError(
            f"Не найден файл: {RAW_WHITELIST_PATH}"
        )

    rows, encoding = read_raw_whitelist(
        RAW_WHITELIST_PATH
    )

    valid_domains: set[str] = set()
    invalid_values: list[str] = []

    for row in rows:
        original_domain = str(
            row.get("domain", "")
        )

        normalized_domain = normalize_domain(
            original_domain
        )

        if normalized_domain is None:
            invalid_values.append(
                original_domain
            )
            continue

        valid_domains.add(
            normalized_domain
        )

    sorted_domains = sorted(
        valid_domains
    )

    PROCESSED_WHITELIST_PATH.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    with PROCESSED_WHITELIST_PATH.open(
        mode="w",
        encoding="utf-8",
        newline="",
    ) as file:
        writer = csv.DictWriter(
            file,
            fieldnames=[
                "domain",
                "trust_level",
                "source",
                "active",
            ],
        )

        writer.writeheader()

        for domain in sorted_domains:
            writer.writerow(
                {
                    "domain": domain,
                    "trust_level": "public_known",
                    "source": "coursework_whitelist",
                    "active": "true",
                }
            )

    duplicate_count = (
        len(rows)
        - len(valid_domains)
        - len(invalid_values)
    )

    print("=" * 60)
    print("ПОДГОТОВКА ПУБЛИЧНОГО WHITELIST")
    print("=" * 60)

    print(
        f"Исходная кодировка: {encoding}"
    )

    print(
        f"Строк в исходном файле: {len(rows)}"
    )

    print(
        f"Уникальных корректных доменов: "
        f"{len(valid_domains)}"
    )

    print(
        f"Удалено повторов: {duplicate_count}"
    )

    print(
        f"Некорректных значений: "
        f"{len(invalid_values)}"
    )

    print(
        f"Результат сохранён: "
        f"{PROCESSED_WHITELIST_PATH}"
    )

    if invalid_values:
        print("\nНекорректные значения:")

        for value in invalid_values:
            print(f"— {value}")


if __name__ == "__main__":
    prepare_whitelist()