from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

import pandas as pd

from app.analyzers.url.normalizer import (
    UrlNormalizationError,
    normalize_url,
)


PROJECT_ROOT = Path(__file__).resolve().parents[1]

RAW_DATASET_PATH = (
    PROJECT_ROOT
    / "data"
    / "raw"
    / "dataset.csv"
)

PROCESSED_DATASET_PATH = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "url_dataset_clean.csv"
)

TEMP_DATASET_PATH = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "_url_dataset_normalized_temp.csv"
)

REPORT_PATH = (
    PROJECT_ROOT
    / "reports"
    / "ml"
    / "dataset_preparation_report.json"
)

CHUNK_SIZE = 50_000

LABEL_MAP = {
    "legitimate": 0,
    "phishing": 1,
}


def get_source_columns(
    columns: list[str],
) -> tuple[str, str]:
    """
    Определяет названия столбцов URL и метки.
    """

    if "url" not in columns:
        raise ValueError(
            "dataset.csv должен содержать столбец url."
        )

    if "label" in columns:
        return "url", "label"

    if "type" in columns:
        return "url", "type"

    raise ValueError(
        "dataset.csv должен содержать "
        "столбец label или type."
    )


def normalize_label(
    raw_label: object,
) -> int | None:
    """
    Преобразует текстовую или числовую метку
    в 0 для legitimate и 1 для phishing.
    """

    if pd.isna(raw_label):
        return None

    prepared = str(raw_label).strip().lower()

    if prepared in LABEL_MAP:
        return LABEL_MAP[prepared]

    if prepared in {"0", "0.0"}:
        return 0

    if prepared in {"1", "1.0"}:
        return 1

    return None


def prepare_dataset() -> None:
    """
    Нормализует исходный датасет и создаёт
    воспроизводимую очищенную версию.

    Удаляются:
    - строки с неизвестной меткой;
    - URL, не прошедшие нормализацию;
    - конфликтующие записи, где один нормализованный
      URL имеет разные метки;
    - повторы одного нормализованного URL.
    """

    if not RAW_DATASET_PATH.exists():
        raise FileNotFoundError(
            f"Не найден датасет: {RAW_DATASET_PATH}"
        )

    PROCESSED_DATASET_PATH.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    REPORT_PATH.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    if TEMP_DATASET_PATH.exists():
        TEMP_DATASET_PATH.unlink()

    rejection_reasons: Counter[str] = Counter()
    unknown_labels = 0
    input_rows = 0
    accepted_rows_before_deduplication = 0
    wrote_header = False

    reader = pd.read_csv(
        RAW_DATASET_PATH,
        chunksize=CHUNK_SIZE,
    )

    for chunk_number, chunk in enumerate(
        reader,
        start=1,
    ):
        input_rows += len(chunk)

        url_column, label_column = get_source_columns(
            list(chunk.columns)
        )

        prepared_records: list[dict[str, object]] = []

        source_rows = chunk[
            [url_column, label_column]
        ].itertuples(
            index=False,
            name=None,
        )

        for raw_url, raw_label in source_rows:
            label = normalize_label(
                raw_label
            )

            if label is None:
                unknown_labels += 1
                continue

            try:
                normalized = normalize_url(
                    str(raw_url)
                )
            except UrlNormalizationError as error:
                rejection_reasons[str(error)] += 1
                continue
            except Exception as error:
                rejection_reasons[
                    f"Непредвиденная ошибка: "
                    f"{type(error).__name__}"
                ] += 1
                continue

            prepared_records.append(
                {
                    "original_url": str(raw_url),
                    "normalized_url": (
                        normalized.normalized_url
                    ),
                    "hostname": normalized.hostname,
                    "registered_domain": (
                        normalized.registered_domain
                    ),
                    "scheme": normalized.scheme,
                    "path": normalized.path,
                    "query": normalized.query,
                    "port": normalized.port,
                    "has_userinfo": int(
                        normalized.has_userinfo
                    ),
                    "is_ip": int(
                        normalized.is_ip
                    ),
                    "subdomain_count": (
                        normalized.subdomain_count
                    ),
                    "is_internationalized": int(
                        normalized.is_internationalized
                    ),
                    "has_mixed_scripts": int(
                        normalized.has_mixed_scripts
                    ),
                    "label": label,
                }
            )

        prepared_chunk = pd.DataFrame(
            prepared_records
        )

        if not prepared_chunk.empty:
            prepared_chunk.to_csv(
                TEMP_DATASET_PATH,
                mode="a",
                index=False,
                header=not wrote_header,
                encoding="utf-8",
            )

            wrote_header = True

            accepted_rows_before_deduplication += len(
                prepared_chunk
            )

        print(
            f"Обработан блок {chunk_number}: "
            f"входных строк {len(chunk)}, "
            f"принято {len(prepared_chunk)}"
        )

    if not TEMP_DATASET_PATH.exists():
        raise RuntimeError(
            "После нормализации не осталось "
            "ни одной корректной строки."
        )

    prepared_data = pd.read_csv(
        TEMP_DATASET_PATH
    )

    label_variants = (
        prepared_data
        .groupby("normalized_url")["label"]
        .nunique()
    )

    conflicting_urls = set(
        label_variants[
            label_variants > 1
        ].index
    )

    if conflicting_urls:
        prepared_data = prepared_data[
            ~prepared_data[
                "normalized_url"
            ].isin(conflicting_urls)
        ].copy()

    rows_before_duplicate_removal = len(
        prepared_data
    )

    prepared_data = (
        prepared_data
        .drop_duplicates(
            subset=["normalized_url"],
            keep="first",
        )
        .reset_index(drop=True)
    )

    duplicate_rows_removed = (
        rows_before_duplicate_removal
        - len(prepared_data)
    )

    prepared_data.to_csv(
        PROCESSED_DATASET_PATH,
        index=False,
        encoding="utf-8",
    )

    TEMP_DATASET_PATH.unlink(
        missing_ok=True
    )

    label_distribution = {
        str(int(label)): int(count)
        for label, count
        in prepared_data[
            "label"
        ].value_counts().sort_index().items()
    }

    https_share_by_label: dict[str, float] = {}

    for label, group in prepared_data.groupby(
        "label"
    ):
        https_share_by_label[str(int(label))] = round(
            float(
                (group["scheme"] == "https").mean()
            ),
            6,
        )

    report = {
        "input_path": str(RAW_DATASET_PATH),
        "output_path": str(
            PROCESSED_DATASET_PATH
        ),
        "input_rows": int(input_rows),
        "accepted_before_deduplication": int(
            accepted_rows_before_deduplication
        ),
        "unknown_labels": int(unknown_labels),
        "rejected_url_rows": int(
            sum(rejection_reasons.values())
        ),
        "rejection_reasons": dict(
            rejection_reasons.most_common()
        ),
        "conflicting_normalized_urls_removed": int(
            len(conflicting_urls)
        ),
        "duplicate_normalized_urls_removed": int(
            duplicate_rows_removed
        ),
        "final_rows": int(
            len(prepared_data)
        ),
        "unique_registered_domains": int(
            prepared_data[
                "registered_domain"
            ].nunique()
        ),
        "label_distribution": (
            label_distribution
        ),
        "https_share_by_label": (
            https_share_by_label
        ),
    }

    REPORT_PATH.write_text(
        json.dumps(
            report,
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    print("\n" + "=" * 70)
    print("ПОДГОТОВКА ДАТАСЕТА ЗАВЕРШЕНА")
    print("=" * 70)

    print(
        f"Исходных строк: "
        f"{report['input_rows']}"
    )

    print(
        f"Отклонено URL: "
        f"{report['rejected_url_rows']}"
    )

    print(
        f"Конфликтующих URL удалено: "
        f"{report['conflicting_normalized_urls_removed']}"
    )

    print(
        f"Повторов удалено: "
        f"{report['duplicate_normalized_urls_removed']}"
    )

    print(
        f"Итоговых строк: "
        f"{report['final_rows']}"
    )

    print(
        f"Уникальных доменов: "
        f"{report['unique_registered_domains']}"
    )

    print(
        f"Очищенный датасет: "
        f"{PROCESSED_DATASET_PATH}"
    )

    print(
        f"Отчёт: {REPORT_PATH}"
    )


if __name__ == "__main__":
    prepare_dataset()