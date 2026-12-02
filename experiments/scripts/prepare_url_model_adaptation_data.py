from __future__ import annotations

import csv
import hashlib
import json
import random
import sys

from collections import Counter
from datetime import datetime, timezone
from pathlib import Path


PROJECT_ROOT = Path(
    __file__
).resolve().parents[2]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(
        0,
        str(PROJECT_ROOT),
    )


from app.analyzers.url.normalizer import (  # noqa: E402
    UrlNormalizationError,
    normalize_url,
)


EXPERIMENT_ROOT = (
    PROJECT_ROOT
    / "experiments"
)

RAW_DIR = (
    EXPERIMENT_ROOT
    / "data"
    / "raw"
)

PREPARED_DIR = (
    EXPERIMENT_ROOT
    / "data"
    / "prepared"
)

MANIFEST_DIR = (
    EXPERIMENT_ROOT
    / "data"
    / "manifests"
)

RESULTS_DIR = (
    EXPERIMENT_ROOT
    / "results"
)


PHISHTANK_PATH = (
    RAW_DIR
    / "phishtank_verified.csv"
)

TRANCO_PATH = (
    RAW_DIR
    / "tranco.csv"
)

EXPERIMENT_MANIFEST_PATH = (
    MANIFEST_DIR
    / "url_dataset_manifest.csv"
)

OLD_DATASET_PATH = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "url_dataset_clean.csv"
)


OUTPUT_PATH = (
    PREPARED_DIR
    / "url_model_adaptation_train.csv"
)

REPORT_PATH = (
    RESULTS_DIR
    / "url_model_adaptation_data_report.json"
)


RANDOM_SEED = 4242

TARGET_PER_CLASS = 5_000

TRANCO_POOL_SIZE = 100_000


OUTPUT_FIELDS = [
    "original_url",
    "normalized_url",
    "registered_domain",
    "label",
    "source",
]


def normalize_domain(
    value: object,
) -> str:
    return (
        str(value)
        .strip()
        .lower()
        .rstrip(".")
    )


def sha256_file(
    path: Path,
) -> str:
    digest = hashlib.sha256()

    with path.open(
        "rb"
    ) as file:
        for chunk in iter(
            lambda: file.read(
                1024 * 1024
            ),
            b"",
        ):
            digest.update(
                chunk
            )

    return digest.hexdigest()


def load_experiment_holdout_domains(
) -> set[str]:

    if not (
        EXPERIMENT_MANIFEST_PATH
        .exists()
    ):
        raise FileNotFoundError(
            "Не найден manifest: "
            f"{EXPERIMENT_MANIFEST_PATH}"
        )

    domains: set[str] = set()

    with (
        EXPERIMENT_MANIFEST_PATH.open(
            "r",
            encoding="utf-8-sig",
            newline="",
        )
    ) as file:

        reader = csv.DictReader(
            file
        )

        for row in reader:
            domain = (
                normalize_domain(
                    row.get(
                        "registered_domain",
                        "",
                    )
                )
            )

            if domain:
                domains.add(
                    domain
                )

    return domains


def load_old_training_domains(
) -> set[str]:

    if not OLD_DATASET_PATH.exists():
        raise FileNotFoundError(
            "Не найден старый "
            "URL training dataset: "
            f"{OLD_DATASET_PATH}"
        )

    domains: set[str] = set()

    with OLD_DATASET_PATH.open(
        "r",
        encoding="utf-8-sig",
        newline="",
    ) as file:

        reader = csv.DictReader(
            file
        )

        if (
            "registered_domain"
            not in (
                reader.fieldnames
                or []
            )
        ):
            raise RuntimeError(
                "В старом dataset нет "
                "registered_domain."
            )

        for row in reader:
            domain = (
                normalize_domain(
                    row.get(
                        "registered_domain",
                        "",
                    )
                )
            )

            if domain:
                domains.add(
                    domain
                )

    return domains


def make_row(
    raw_url: str,
    *,
    label: int,
    source: str,
) -> dict[str, object]:

    normalized = (
        normalize_url(
            raw_url
        )
    )

    domain = (
        normalize_domain(
            normalized
            .registered_domain
        )
    )

    if not domain:
        raise ValueError(
            "Пустой registered_domain"
        )

    return {
        "original_url":
            raw_url,

        "normalized_url":
            normalized
            .normalized_url,

        "registered_domain":
            domain,

        "label":
            label,

        "source":
            source,
    }


def load_phishing_candidates(
    excluded_domains: set[str],
) -> dict[
    str,
    dict[str, object]
]:

    if not PHISHTANK_PATH.exists():
        raise FileNotFoundError(
            f"Не найден "
            f"{PHISHTANK_PATH}"
        )

    rng = random.Random(
        RANDOM_SEED + 1
    )

    candidates: dict[
        str,
        dict[str, object]
    ] = {}

    counts: Counter[
        str
    ] = Counter()


    with PHISHTANK_PATH.open(
        "r",
        encoding="utf-8-sig",
        newline="",
    ) as file:

        reader = csv.DictReader(
            file
        )

        for source_row in reader:

            verified = (
                str(
                    source_row.get(
                        "verified",
                        "",
                    )
                )
                .strip()
                .lower()
            )

            if verified != "yes":
                continue

            raw_url = str(
                source_row.get(
                    "url",
                    "",
                )
            ).strip()

            if not raw_url:
                continue

            try:
                row = make_row(
                    raw_url,
                    label=1,
                    source=(
                        "phishtank"
                    ),
                )

            except (
                UrlNormalizationError,
                ValueError,
            ):
                continue

            domain = str(
                row[
                    "registered_domain"
                ]
            )

            if (
                domain
                in excluded_domains
            ):
                continue

            counts[
                domain
            ] += 1

            count = counts[
                domain
            ]

            # Один случайный URL
            # на registered domain.
            if (
                domain
                not in candidates

                or rng.randrange(
                    count
                )
                == 0
            ):
                candidates[
                    domain
                ] = row

    return candidates


def sample_tranco_pool(
) -> list[
    tuple[str, str]
]:

    if not TRANCO_PATH.exists():
        raise FileNotFoundError(
            f"Не найден "
            f"{TRANCO_PATH}"
        )

    rng = random.Random(
        RANDOM_SEED + 2
    )

    reservoir: list[
        tuple[str, str]
    ] = []

    seen = 0


    with TRANCO_PATH.open(
        "r",
        encoding="utf-8-sig",
        newline="",
    ) as file:

        reader = csv.reader(
            file
        )

        for row in reader:

            if len(row) < 2:
                continue

            rank = str(
                row[0]
            ).strip()

            domain = (
                normalize_domain(
                    row[1]
                )
            )

            if not domain:
                continue

            seen += 1

            item = (
                rank,
                domain,
            )

            if (
                len(reservoir)
                < TRANCO_POOL_SIZE
            ):
                reservoir.append(
                    item
                )

                continue

            index = rng.randrange(
                seen
            )

            if (
                index
                < TRANCO_POOL_SIZE
            ):
                reservoir[
                    index
                ] = item

    return reservoir


def load_legitimate_candidates(
    excluded_domains: set[str],
) -> dict[
    str,
    dict[str, object]
]:

    candidates: dict[
        str,
        dict[str, object]
    ] = {}

    for (
        _rank,
        domain,
    ) in sample_tranco_pool():

        raw_url = (
            f"https://{domain}/"
        )

        try:
            row = make_row(
                raw_url,
                label=0,
                source="tranco",
            )

        except (
            UrlNormalizationError,
            ValueError,
        ):
            continue

        registered_domain = str(
            row[
                "registered_domain"
            ]
        )

        if (
            registered_domain
            in excluded_domains
        ):
            continue

        candidates.setdefault(
            registered_domain,
            row,
        )

    return candidates


def select_rows(
    candidates: dict[
        str,
        dict[str, object]
    ],
    *,
    count: int,
    seed: int,
) -> list[
    dict[str, object]
]:

    domains = sorted(
        candidates
    )

    random.Random(
        seed
    ).shuffle(
        domains
    )

    if len(domains) < count:
        raise RuntimeError(
            "Недостаточно кандидатов: "
            f"нужно {count}, "
            f"доступно {len(domains)}."
        )

    return [
        candidates[
            domain
        ]
        for domain
        in domains[:count]
    ]


def write_csv(
    rows: list[
        dict[str, object]
    ],
) -> None:

    OUTPUT_PATH.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    with OUTPUT_PATH.open(
        "w",
        encoding="utf-8-sig",
        newline="",
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=(
                OUTPUT_FIELDS
            ),
        )

        writer.writeheader()

        writer.writerows(
            rows
        )


def main() -> None:

    RESULTS_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )


    print(
        "=" * 72
    )

    print(
        "T5.3 — PREPARE URL "
        "MODEL ADAPTATION DATA"
    )

    print(
        "=" * 72
    )


    holdout_domains = (
        load_experiment_holdout_domains()
    )

    old_training_domains = (
        load_old_training_domains()
    )


    excluded_domains = (
        holdout_domains
        | old_training_domains
    )


    print(
        "\nExperiment holdout domains: "
        f"{len(holdout_domains)}"
    )

    print(
        "Old training domains: "
        f"{len(old_training_domains)}"
    )

    print(
        "Excluded union: "
        f"{len(excluded_domains)}"
    )


    print(
        "\nReading PhishTank..."
    )

    phishing_candidates = (
        load_phishing_candidates(
            excluded_domains
        )
    )


    print(
        "Available fresh "
        "phishing domains: "
        f"{len(phishing_candidates)}"
    )


    print(
        "\nReading Tranco..."
    )

    legitimate_candidates = (
        load_legitimate_candidates(
            excluded_domains
        )
    )


    # Не допускаем домен
    # одновременно в двух классах.
    conflicts = (
        set(
            phishing_candidates
        )
        & set(
            legitimate_candidates
        )
    )


    for domain in conflicts:
        phishing_candidates.pop(
            domain,
            None,
        )

        legitimate_candidates.pop(
            domain,
            None,
        )


    print(
        "Available fresh "
        "legitimate domains: "
        f"{len(legitimate_candidates)}"
    )

    print(
        "Cross-label conflicts removed: "
        f"{len(conflicts)}"
    )


    phishing_rows = (
        select_rows(
            phishing_candidates,

            count=(
                TARGET_PER_CLASS
            ),

            seed=(
                RANDOM_SEED + 10
            ),
        )
    )


    legitimate_rows = (
        select_rows(
            legitimate_candidates,

            count=(
                TARGET_PER_CLASS
            ),

            seed=(
                RANDOM_SEED + 20
            ),
        )
    )


    output_rows = [
        *phishing_rows,
        *legitimate_rows,
    ]


    random.Random(
        RANDOM_SEED + 30
    ).shuffle(
        output_rows
    )


    output_domains = {
        str(
            row[
                "registered_domain"
            ]
        )
        for row
        in output_rows
    }


    overlap_holdout = (
        output_domains
        & holdout_domains
    )

    overlap_old = (
        output_domains
        & old_training_domains
    )


    if overlap_holdout:
        raise RuntimeError(
            "Adaptation dataset "
            "пересекается с "
            "validation/final."
        )


    if overlap_old:
        raise RuntimeError(
            "Adaptation dataset "
            "пересекается со "
            "старым training dataset."
        )


    write_csv(
        output_rows
    )


    report = {
        "experiment_stage":
            "T5.3",

        "created_at_utc":
            datetime.now(
                timezone.utc
            ).isoformat(),

        "random_seed":
            RANDOM_SEED,

        "target_per_class":
            TARGET_PER_CLASS,

        "rows":
            len(
                output_rows
            ),

        "phishing_rows":
            len(
                phishing_rows
            ),

        "legitimate_rows":
            len(
                legitimate_rows
            ),

        "unique_domains":
            len(
                output_domains
            ),

        "excluded": {
            "experiment_holdout_domains":
                len(
                    holdout_domains
                ),

            "old_training_domains":
                len(
                    old_training_domains
                ),
        },

        "integrity": {
            "overlap_with_validation_or_final":
                len(
                    overlap_holdout
                ),

            "overlap_with_old_training":
                len(
                    overlap_old
                ),

            "cross_label_conflicts_removed":
                len(
                    conflicts
                ),
        },

        "output": {
            "path":
                str(
                    OUTPUT_PATH
                ),

            "sha256":
                sha256_file(
                    OUTPUT_PATH
                ),
        },

        "methodology": {
            "phishing_source":
                "PhishTank verified",

            "legitimate_source":
                "Tranco",

            "grouping":
                (
                    "one URL per "
                    "registered domain"
                ),

            "critical_rule":
                (
                    "No registered domain "
                    "may occur in current "
                    "validation, final test, "
                    "or previous model "
                    "training dataset."
                ),
        },
    }


    REPORT_PATH.write_text(
        json.dumps(
            report,
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )


    print(
        "\n"
        + "=" * 72
    )

    print(
        "ADAPTATION DATA READY"
    )

    print(
        "=" * 72
    )

    print(
        "Rows: "
        f"{len(output_rows)}"
    )

    print(
        "Phishing: "
        f"{len(phishing_rows)}"
    )

    print(
        "Legitimate: "
        f"{len(legitimate_rows)}"
    )

    print(
        "Unique domains: "
        f"{len(output_domains)}"
    )

    print(
        "Overlap with validation/final: "
        f"{len(overlap_holdout)}"
    )

    print(
        "Overlap with old training: "
        f"{len(overlap_old)}"
    )

    print(
        f"\nDataset: {OUTPUT_PATH}"
    )

    print(
        f"Report:  {REPORT_PATH}"
    )


if __name__ == "__main__":
    main()