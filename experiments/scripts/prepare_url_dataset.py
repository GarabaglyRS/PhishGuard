from __future__ import annotations

import argparse
import csv
import hashlib
import json
import random
import sys

from collections import Counter
from dataclasses import dataclass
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


DEFAULT_PHISHTANK_PATH = (
    RAW_DIR
    / "phishtank_verified.csv"
)

DEFAULT_TRANCO_PATH = (
    RAW_DIR
    / "tranco.csv"
)

DEFAULT_TRAINING_DATASET_PATH = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "url_dataset_clean.csv"
)


DEFAULT_VALIDATION_PER_CLASS = 200

DEFAULT_FINAL_PER_CLASS = 300

DEFAULT_RANDOM_SEED = 42

DEFAULT_TRANCO_POOL_SIZE = 50_000


MANIFEST_FIELDS = [
    "sample_id",
    "split",
    "true_label",
    "label",
    "source",
    "source_id",
    "source_rank",
    "source_target",
    "source_online",
    "url",
    "normalized_url",
    "hostname",
    "registered_domain",
    "group_id",
    "url_sha256",
]


@dataclass(
    frozen=True
)
class UrlCandidate:
    source: str

    source_id: str

    source_rank: str

    source_target: str

    source_online: str

    url: str

    normalized_url: str

    hostname: str

    registered_domain: str


def sha256_text(
    value: str,
) -> str:
    return hashlib.sha256(
        value.encode(
            "utf-8"
        )
    ).hexdigest()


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


def normalize_domain_text(
    value: object,
) -> str:
    return (
        str(value)
        .strip()
        .lower()
        .rstrip(".")
    )


def load_training_domains(
    path: Path,
    *,
    allow_missing: bool,
) -> tuple[
    set[str],
    dict[str, object],
]:
    """
    Загружает все registered domains
    из старого очищенного ML-dataset.

    Они полностью исключаются
    из нового эксперимента.
    """

    if not path.exists():
        if not allow_missing:
            raise FileNotFoundError(
                "Не найден очищенный датасет, "
                "использованный для URL ML: "
                f"{path}\n"
                "Он нужен, чтобы исключить "
                "пересечение registered domains "
                "между предыдущим ML dataset "
                "и новым экспериментом."
            )

        return (
            set(),
            {
                "status":
                    "skipped_missing",

                "path":
                    str(path),

                "unique_registered_domains":
                    0,
            },
        )

    domains: set[str] = set()

    rows = 0

    with path.open(
        "r",
        encoding="utf-8-sig",
        newline="",
    ) as file:
        reader = csv.DictReader(
            file
        )

        if not reader.fieldnames:
            raise ValueError(
                "Training dataset пуст."
            )

        if (
            "registered_domain"
            not in reader.fieldnames
        ):
            raise ValueError(
                "Training dataset должен "
                "содержать столбец "
                "registered_domain."
            )

        for row in reader:
            rows += 1

            domain = (
                normalize_domain_text(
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

    return (
        domains,
        {
            "status":
                "checked",

            "path":
                str(path),

            "rows":
                rows,

            "unique_registered_domains":
                len(domains),

            "sha256":
                sha256_file(
                    path
                ),
        },
    )


def make_candidate(
    *,
    raw_url: str,

    source: str,

    source_id: str = "",

    source_rank: str = "",

    source_target: str = "",

    source_online: str = "",
) -> UrlCandidate:
    """
    Использует тот же нормализатор,
    что и сам URL Analyzer.

    Поэтому registered_domain
    в эксперименте вычисляется
    по тем же правилам.
    """

    normalized = normalize_url(
        raw_url
    )

    return UrlCandidate(
        source=source,

        source_id=(
            str(source_id).strip()
        ),

        source_rank=(
            str(source_rank).strip()
        ),

        source_target=(
            str(source_target).strip()
        ),

        source_online=(
            str(source_online).strip()
        ),

        url=(
            str(raw_url).strip()
        ),

        normalized_url=(
            normalized.normalized_url
        ),

        hostname=(
            normalized.hostname
        ),

        registered_domain=(
            normalize_domain_text(
                normalized
                .registered_domain
            )
        ),
    )


def load_phishtank_candidates(
    path: Path,
    *,
    seed: int,
) -> tuple[
    dict[
        str,
        UrlCandidate,
    ],
    dict[str, object],
]:
    """
    Читает verified PhishTank feed.

    Оставляет:
    - только verified=yes;
    - только URL,
      которые принимает наш normalizer;
    - один случайный представитель
      каждого registered_domain.
    """

    if not path.exists():
        raise FileNotFoundError(
            "Не найден PhishTank CSV: "
            f"{path}"
        )

    rng = random.Random(
        seed
    )

    candidates_by_domain: dict[
        str,
        UrlCandidate,
    ] = {}

    domain_seen_counts: Counter[
        str
    ] = Counter()

    seen_normalized_urls: set[
        str
    ] = set()

    rejection_reasons: Counter[
        str
    ] = Counter()

    input_rows = 0

    verified_rows = 0

    exact_duplicate_urls = 0

    repeated_domain_rows = 0

    with path.open(
        "r",
        encoding="utf-8-sig",
        newline="",
    ) as file:
        reader = csv.DictReader(
            file
        )

        required = {
            "phish_id",
            "url",
            "verified",
        }

        missing = (
            required
            - set(
                reader.fieldnames
                or []
            )
        )

        if missing:
            raise ValueError(
                "PhishTank CSV "
                "не содержит столбцы: "
                + ", ".join(
                    sorted(
                        missing
                    )
                )
            )

        for row in reader:
            input_rows += 1

            verified = (
                str(
                    row.get(
                        "verified",
                        "",
                    )
                )
                .strip()
                .lower()
            )

            if verified != "yes":
                continue

            verified_rows += 1

            raw_url = (
                str(
                    row.get(
                        "url",
                        "",
                    )
                )
                .strip()
            )

            if not raw_url:
                rejection_reasons[
                    "empty_url"
                ] += 1

                continue

            try:
                candidate = (
                    make_candidate(
                        raw_url=(
                            raw_url
                        ),

                        source=(
                            "phishtank"
                        ),

                        source_id=(
                            str(
                                row.get(
                                    "phish_id",
                                    "",
                                )
                            )
                        ),

                        source_target=(
                            str(
                                row.get(
                                    "target",
                                    "",
                                )
                            )
                        ),

                        source_online=(
                            str(
                                row.get(
                                    "online",
                                    "",
                                )
                            )
                        ),
                    )
                )

            except (
                UrlNormalizationError
            ) as error:
                rejection_reasons[
                    "normalization: "
                    f"{error}"
                ] += 1

                continue

            except Exception as error:
                rejection_reasons[
                    "unexpected: "
                    f"{type(error).__name__}"
                ] += 1

                continue

            if (
                candidate.normalized_url
                in seen_normalized_urls
            ):
                exact_duplicate_urls += 1

                continue

            seen_normalized_urls.add(
                candidate.normalized_url
            )

            domain = (
                candidate
                .registered_domain
            )

            if not domain:
                rejection_reasons[
                    "empty_registered_domain"
                ] += 1

                continue

            domain_seen_counts[
                domain
            ] += 1

            count = (
                domain_seen_counts[
                    domain
                ]
            )

            if count > 1:
                repeated_domain_rows += 1

            # Reservoir sampling
            # внутри одного домена.
            #
            # Если один registered domain
            # содержит много phishing URL,
            # выбирается только один
            # случайный представитель.
            if (
                domain
                not in
                candidates_by_domain

                or rng.randrange(
                    count
                )
                == 0
            ):
                candidates_by_domain[
                    domain
                ] = candidate

    report = {
        "path":
            str(path),

        "sha256":
            sha256_file(
                path
            ),

        "input_rows":
            input_rows,

        "verified_rows":
            verified_rows,

        "unique_normalized_urls":
            len(
                seen_normalized_urls
            ),

        "exact_duplicate_urls_removed":
            exact_duplicate_urls,

        "rows_sharing_registered_domain":
            repeated_domain_rows,

        "unique_registered_domains_before_exclusions":
            len(
                candidates_by_domain
            ),

        "rejected_rows":
            int(
                sum(
                    rejection_reasons
                    .values()
                )
            ),

        "rejection_reasons":
            dict(
                rejection_reasons
                .most_common(
                    20
                )
            ),
    }

    return (
        candidates_by_domain,
        report,
    )


def reservoir_sample_tranco_rows(
    path: Path,
    *,
    pool_size: int,
    seed: int,
) -> tuple[
    list[
        tuple[str, str]
    ],
    int,
    int,
]:
    """
    Выбирает случайный pool
    из всего Tranco.

    Поэтому legitimate class
    не состоит только из
    первых самых популярных сайтов.
    """

    if not path.exists():
        raise FileNotFoundError(
            "Не найден Tranco CSV: "
            f"{path}"
        )

    rng = random.Random(
        seed
    )

    reservoir: list[
        tuple[str, str]
    ] = []

    valid_rows_seen = 0

    malformed_rows = 0

    with path.open(
        "r",
        encoding="utf-8-sig",
        newline="",
    ) as file:
        reader = csv.reader(
            file
        )

        for row in reader:
            if len(row) < 2:
                malformed_rows += 1

                continue

            rank = (
                str(
                    row[0]
                )
                .strip()
            )

            domain = (
                normalize_domain_text(
                    row[1]
                )
            )

            if (
                not rank
                or not domain
            ):
                malformed_rows += 1

                continue

            valid_rows_seen += 1

            item = (
                rank,
                domain,
            )

            if (
                len(reservoir)
                < pool_size
            ):
                reservoir.append(
                    item
                )

                continue

            index = rng.randrange(
                valid_rows_seen
            )

            if index < pool_size:
                reservoir[
                    index
                ] = item

    return (
        reservoir,
        valid_rows_seen,
        malformed_rows,
    )


def load_tranco_candidates(
    path: Path,
    *,
    pool_size: int,
    seed: int,
) -> tuple[
    dict[
        str,
        UrlCandidate,
    ],
    dict[str, object],
]:
    """
    Из Tranco выбирается случайный
    воспроизводимый pool доменов.

    Для каждого строится:
    https://domain/
    """

    (
        sampled_rows,
        valid_rows_seen,
        malformed_rows,
    ) = (
        reservoir_sample_tranco_rows(
            path,

            pool_size=pool_size,

            seed=seed,
        )
    )

    candidates_by_domain: dict[
        str,
        UrlCandidate,
    ] = {}

    rejection_reasons: Counter[
        str
    ] = Counter()

    for (
        rank,
        raw_domain,
    ) in sampled_rows:

        raw_url = (
            f"https://"
            f"{raw_domain}/"
        )

        try:
            candidate = make_candidate(
                raw_url=raw_url,

                source="tranco",

                source_id=rank,

                source_rank=rank,
            )

        except (
            UrlNormalizationError
        ) as error:
            rejection_reasons[
                "normalization: "
                f"{error}"
            ] += 1

            continue

        except Exception as error:
            rejection_reasons[
                "unexpected: "
                f"{type(error).__name__}"
            ] += 1

            continue

        domain = (
            candidate
            .registered_domain
        )

        if not domain:
            rejection_reasons[
                "empty_registered_domain"
            ] += 1

            continue

        previous = (
            candidates_by_domain
            .get(
                domain
            )
        )

        if previous is None:
            candidates_by_domain[
                domain
            ] = candidate

            continue

        # Несколько Tranco-записей
        # могут свестись к одному
        # registered domain.
        #
        # В таком случае сохраняем
        # запись с лучшим rank.
        try:
            current_rank = int(
                candidate
                .source_rank
            )

            previous_rank = int(
                previous
                .source_rank
            )

        except ValueError:
            current_rank = (
                10**12
            )

            previous_rank = (
                10**12
            )

        if (
            current_rank
            < previous_rank
        ):
            candidates_by_domain[
                domain
            ] = candidate

    report = {
        "path":
            str(path),

        "sha256":
            sha256_file(
                path
            ),

        "valid_rows_seen":
            valid_rows_seen,

        "malformed_rows":
            malformed_rows,

        "reservoir_pool_size":
            len(
                sampled_rows
            ),

        "unique_registered_domains_before_exclusions":
            len(
                candidates_by_domain
            ),

        "rejected_sampled_rows":
            int(
                sum(
                    rejection_reasons
                    .values()
                )
            ),

        "rejection_reasons":
            dict(
                rejection_reasons
                .most_common(
                    20
                )
            ),

        "construction":
            (
                "Each legitimate "
                "sample is a root "
                "HTTPS URL constructed "
                "from a Tranco domain."
            ),
    }

    return (
        candidates_by_domain,
        report,
    )


def remove_domains(
    candidates: dict[
        str,
        UrlCandidate,
    ],
    domains_to_remove: set[str],
) -> int:
    removable = (
        set(
            candidates
        )
        & domains_to_remove
    )

    for domain in removable:
        candidates.pop(
            domain,
            None,
        )

    return len(
        removable
    )


def choose_domains(
    candidates: dict[
        str,
        UrlCandidate,
    ],
    *,
    count: int,
    seed: int,
) -> list[
    UrlCandidate
]:
    """
    Воспроизводимо выбирает
    уникальные registered domains.
    """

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
            "Недостаточно уникальных "
            "registered domains: "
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


def build_manifest_row(
    *,
    candidate: UrlCandidate,

    split: str,

    true_label: str,

    label: int,

    sample_id: str,
) -> dict[str, object]:

    return {
        "sample_id":
            sample_id,

        "split":
            split,

        "true_label":
            true_label,

        "label":
            label,

        "source":
            candidate.source,

        "source_id":
            candidate.source_id,

        "source_rank":
            candidate.source_rank,

        "source_target":
            candidate.source_target,

        "source_online":
            candidate.source_online,

        "url":
            candidate.url,

        "normalized_url":
            (
                candidate
                .normalized_url
            ),

        "hostname":
            candidate.hostname,

        "registered_domain":
            (
                candidate
                .registered_domain
            ),

        "group_id":
            (
                candidate
                .registered_domain
            ),

        "url_sha256":
            sha256_text(
                candidate.url
            ),
    }


def assign_split_rows(
    *,
    phishing: list[
        UrlCandidate
    ],

    legitimate: list[
        UrlCandidate
    ],

    validation_per_class: int,

    final_per_class: int,

    seed: int,
) -> tuple[
    list[
        dict[str, object]
    ],
    list[
        dict[str, object]
    ],
]:

    validation_rows: list[
        dict[str, object]
    ] = []

    final_rows: list[
        dict[str, object]
    ] = []


    phishing_validation = (
        phishing[
            :validation_per_class
        ]
    )

    phishing_final = (
        phishing[
            validation_per_class:
            validation_per_class
            + final_per_class
        ]
    )


    legitimate_validation = (
        legitimate[
            :validation_per_class
        ]
    )

    legitimate_final = (
        legitimate[
            validation_per_class:
            validation_per_class
            + final_per_class
        ]
    )


    for (
        index,
        candidate,
    ) in enumerate(
        phishing_validation,
        start=1,
    ):
        validation_rows.append(
            build_manifest_row(
                candidate=candidate,

                split=(
                    "validation"
                ),

                true_label=(
                    "phishing"
                ),

                label=1,

                sample_id=(
                    "url_val_"
                    f"phish_{index:04d}"
                ),
            )
        )


    for (
        index,
        candidate,
    ) in enumerate(
        legitimate_validation,
        start=1,
    ):
        validation_rows.append(
            build_manifest_row(
                candidate=candidate,

                split=(
                    "validation"
                ),

                true_label=(
                    "legitimate"
                ),

                label=0,

                sample_id=(
                    "url_val_"
                    f"legit_{index:04d}"
                ),
            )
        )


    for (
        index,
        candidate,
    ) in enumerate(
        phishing_final,
        start=1,
    ):
        final_rows.append(
            build_manifest_row(
                candidate=candidate,

                split=(
                    "final_test"
                ),

                true_label=(
                    "phishing"
                ),

                label=1,

                sample_id=(
                    "url_test_"
                    f"phish_{index:04d}"
                ),
            )
        )


    for (
        index,
        candidate,
    ) in enumerate(
        legitimate_final,
        start=1,
    ):
        final_rows.append(
            build_manifest_row(
                candidate=candidate,

                split=(
                    "final_test"
                ),

                true_label=(
                    "legitimate"
                ),

                label=0,

                sample_id=(
                    "url_test_"
                    f"legit_{index:04d}"
                ),
            )
        )


    random.Random(
        seed + 10_001
    ).shuffle(
        validation_rows
    )

    random.Random(
        seed + 20_001
    ).shuffle(
        final_rows
    )

    return (
        validation_rows,
        final_rows,
    )


def write_csv(
    path: Path,
    rows: list[
        dict[str, object]
    ],
) -> None:

    path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    with path.open(
        "w",
        encoding="utf-8-sig",
        newline="",
    ) as file:
        writer = csv.DictWriter(
            file,

            fieldnames=(
                MANIFEST_FIELDS
            ),

            extrasaction=(
                "ignore"
            ),
        )

        writer.writeheader()

        writer.writerows(
            rows
        )


def assert_dataset_integrity(
    validation_rows: list[
        dict[str, object]
    ],

    final_rows: list[
        dict[str, object]
    ],

    *,
    validation_per_class: int,

    final_per_class: int,
) -> dict[str, object]:

    def label_counts(
        rows: list[
            dict[str, object]
        ],
    ) -> Counter[str]:

        return Counter(
            str(
                row[
                    "true_label"
                ]
            )
            for row in rows
        )


    validation_counts = (
        label_counts(
            validation_rows
        )
    )

    final_counts = (
        label_counts(
            final_rows
        )
    )


    expected_validation = {
        "phishing":
            validation_per_class,

        "legitimate":
            validation_per_class,
    }

    expected_final = {
        "phishing":
            final_per_class,

        "legitimate":
            final_per_class,
    }


    if (
        dict(
            validation_counts
        )
        != expected_validation
    ):
        raise RuntimeError(
            "Нарушен баланс "
            "validation set: "
            f"{dict(validation_counts)}"
        )


    if (
        dict(
            final_counts
        )
        != expected_final
    ):
        raise RuntimeError(
            "Нарушен баланс "
            "final test set: "
            f"{dict(final_counts)}"
        )


    validation_domains = {
        str(
            row[
                "registered_domain"
            ]
        )
        for row
        in validation_rows
    }

    final_domains = {
        str(
            row[
                "registered_domain"
            ]
        )
        for row
        in final_rows
    }


    overlap = (
        validation_domains
        & final_domains
    )


    if overlap:
        examples = sorted(
            overlap
        )[:10]

        raise RuntimeError(
            "Обнаружено пересечение "
            "registered domains "
            "между validation "
            "и final_test: "
            + ", ".join(
                examples
            )
        )


    validation_hashes = {
        str(
            row[
                "url_sha256"
            ]
        )
        for row
        in validation_rows
    }

    final_hashes = {
        str(
            row[
                "url_sha256"
            ]
        )
        for row
        in final_rows
    }


    hash_overlap = (
        validation_hashes
        & final_hashes
    )


    if hash_overlap:
        raise RuntimeError(
            "Один и тот же URL "
            "попал в оба split."
        )


    all_rows = (
        validation_rows
        + final_rows
    )

    domain_to_labels: dict[
        str,
        set[str],
    ] = {}


    for row in all_rows:
        domain = str(
            row[
                "registered_domain"
            ]
        )

        domain_to_labels.setdefault(
            domain,
            set(),
        ).add(
            str(
                row[
                    "true_label"
                ]
            )
        )


    conflicting_domains = {
        domain

        for (
            domain,
            labels,
        )
        in domain_to_labels.items()

        if len(labels) > 1
    }


    if conflicting_domains:
        raise RuntimeError(
            "После подготовки "
            "остались домены "
            "с разными истинными "
            "метками."
        )


    return {
        "validation_rows":
            len(
                validation_rows
            ),

        "validation_label_counts":
            dict(
                validation_counts
            ),

        "validation_unique_domains":
            len(
                validation_domains
            ),

        "final_test_rows":
            len(
                final_rows
            ),

        "final_test_label_counts":
            dict(
                final_counts
            ),

        "final_test_unique_domains":
            len(
                final_domains
            ),

        "registered_domain_overlap_between_splits":
            len(
                overlap
            ),

        "exact_url_overlap_between_splits":
            len(
                hash_overlap
            ),

        "conflicting_labels_by_domain":
            len(
                conflicting_domains
            ),
    }


def parse_args(
) -> argparse.Namespace:

    parser = argparse.ArgumentParser(
        description=(
            "Подготовка независимого "
            "URL validation/final "
            "dataset для "
            "экспериментов PhishGuard."
        )
    )


    parser.add_argument(
        "--phishtank",

        type=Path,

        default=(
            DEFAULT_PHISHTANK_PATH
        ),
    )


    parser.add_argument(
        "--tranco",

        type=Path,

        default=(
            DEFAULT_TRANCO_PATH
        ),
    )


    parser.add_argument(
        "--training-dataset",

        type=Path,

        default=(
            DEFAULT_TRAINING_DATASET_PATH
        ),
    )


    parser.add_argument(
        "--validation-per-class",

        type=int,

        default=(
            DEFAULT_VALIDATION_PER_CLASS
        ),
    )


    parser.add_argument(
        "--final-per-class",

        type=int,

        default=(
            DEFAULT_FINAL_PER_CLASS
        ),
    )


    parser.add_argument(
        "--tranco-pool-size",

        type=int,

        default=(
            DEFAULT_TRANCO_POOL_SIZE
        ),
    )


    parser.add_argument(
        "--seed",

        type=int,

        default=(
            DEFAULT_RANDOM_SEED
        ),
    )


    parser.add_argument(
        "--allow-missing-training-dataset",

        action="store_true",

        help=(
            "Разрешить подготовку "
            "без проверки пересечения "
            "с URL ML training dataset. "
            "Не использовать для "
            "финального эксперимента."
        ),
    )


    return parser.parse_args()


def main() -> None:
    args = parse_args()


    if (
        args.validation_per_class
        <= 0
    ):
        raise ValueError(
            "validation-per-class "
            "должен быть > 0."
        )


    if (
        args.final_per_class
        <= 0
    ):
        raise ValueError(
            "final-per-class "
            "должен быть > 0."
        )


    total_per_class = (
        args.validation_per_class
        + args.final_per_class
    )


    minimum_pool = max(
        total_per_class * 10,
        5_000,
    )


    if (
        args.tranco_pool_size
        < minimum_pool
    ):
        raise ValueError(
            "tranco-pool-size "
            "слишком мал. "
            "Используй не менее "
            f"{minimum_pool}."
        )


    PREPARED_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    MANIFEST_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    RESULTS_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )


    print(
        "=" * 72
    )

    print(
        "T3.1 — ПОДГОТОВКА "
        "URL EXPERIMENT DATASET"
    )

    print(
        "=" * 72
    )


    print(
        "\n[1/6] "
        "Читаем training domains..."
    )

    (
        training_domains,
        training_report,
    ) = load_training_domains(
        args.training_dataset,

        allow_missing=(
            args
            .allow_missing_training_dataset
        ),
    )


    print(
        "Training domains: "
        f"{len(training_domains)}"
    )


    print(
        "\n[2/6] "
        "Обрабатываем PhishTank..."
    )

    (
        phishing_candidates,
        phishtank_report,
    ) = load_phishtank_candidates(
        args.phishtank,

        seed=(
            args.seed
            + 101
        ),
    )


    print(
        "PhishTank unique domains: "
        f"{len(phishing_candidates)}"
    )


    print(
        "\n[3/6] "
        "Формируем случайный "
        "Tranco pool..."
    )

    (
        legitimate_candidates,
        tranco_report,
    ) = load_tranco_candidates(
        args.tranco,

        pool_size=(
            args.tranco_pool_size
        ),

        seed=(
            args.seed
            + 202
        ),
    )


    print(
        "Tranco candidate domains: "
        f"{len(legitimate_candidates)}"
    )


    print(
        "\n[4/6] "
        "Удаляем contamination/"
        "conflicts..."
    )


    phishing_training_overlap = (
        remove_domains(
            phishing_candidates,
            training_domains,
        )
    )


    legitimate_training_overlap = (
        remove_domains(
            legitimate_candidates,
            training_domains,
        )
    )


    cross_label_conflicts = (
        set(
            phishing_candidates
        )
        & set(
            legitimate_candidates
        )
    )


    cross_label_conflict_count = (
        len(
            cross_label_conflicts
        )
    )


    remove_domains(
        phishing_candidates,
        cross_label_conflicts,
    )


    remove_domains(
        legitimate_candidates,
        cross_label_conflicts,
    )


    print(
        "Удалено domain overlap "
        "с training: "
        f"phishing="
        f"{phishing_training_overlap}, "
        f"legitimate="
        f"{legitimate_training_overlap}"
    )


    print(
        "Удалено cross-label "
        "domain conflicts: "
        f"{cross_label_conflict_count}"
    )


    print(
        "\n[5/6] "
        "Выбираем balanced samples..."
    )


    phishing_selected = (
        choose_domains(
            phishing_candidates,

            count=(
                total_per_class
            ),

            seed=(
                args.seed
                + 303
            ),
        )
    )


    legitimate_selected = (
        choose_domains(
            legitimate_candidates,

            count=(
                total_per_class
            ),

            seed=(
                args.seed
                + 404
            ),
        )
    )


    (
        validation_rows,
        final_rows,
    ) = assign_split_rows(
        phishing=(
            phishing_selected
        ),

        legitimate=(
            legitimate_selected
        ),

        validation_per_class=(
            args
            .validation_per_class
        ),

        final_per_class=(
            args.final_per_class
        ),

        seed=args.seed,
    )


    integrity_report = (
        assert_dataset_integrity(
            validation_rows,

            final_rows,

            validation_per_class=(
                args
                .validation_per_class
            ),

            final_per_class=(
                args.final_per_class
            ),
        )
    )


    print(
        "\n[6/6] "
        "Сохраняем файлы..."
    )


    validation_path = (
        PREPARED_DIR
        / "url_validation.csv"
    )


    final_path = (
        PREPARED_DIR
        / "url_final_test.csv"
    )


    manifest_path = (
        MANIFEST_DIR
        / "url_dataset_manifest.csv"
    )


    report_path = (
        RESULTS_DIR
        / (
            "url_dataset_"
            "preparation_report.json"
        )
    )


    write_csv(
        validation_path,
        validation_rows,
    )


    write_csv(
        final_path,
        final_rows,
    )


    write_csv(
        manifest_path,
        (
            validation_rows
            + final_rows
        ),
    )


    report = {
        "experiment_stage":
            "T3.1",

        "created_at_utc":
            datetime.now(
                timezone.utc
            ).isoformat(),

        "random_seed":
            args.seed,

        "methodology": {
            "class_balance":
                (
                    "Equal phishing/"
                    "legitimate counts "
                    "inside each split."
                ),

            "grouping":
                (
                    "One selected URL "
                    "per registered_domain."
                ),

            "split_isolation":
                (
                    "registered_domain "
                    "groups cannot appear "
                    "in both validation "
                    "and final_test."
                ),

            "training_contamination_control":
                (
                    "All registered "
                    "domains present in "
                    "the previous URL ML "
                    "clean dataset are "
                    "removed before "
                    "experimental sampling."
                ),

            "cross_label_conflict_control":
                (
                    "A registered domain "
                    "occurring in both "
                    "PhishTank and Tranco "
                    "candidate pools is "
                    "removed from both "
                    "classes."
                ),

            "final_test_rule":
                (
                    "Do not use final_test "
                    "to tune thresholds, "
                    "weights, bonuses, "
                    "or policies."
                ),
        },

        "requested_counts": {
            "validation_per_class":
                (
                    args
                    .validation_per_class
                ),

            "final_test_per_class":
                (
                    args
                    .final_per_class
                ),

            "total_per_class":
                total_per_class,
        },

        "training_dataset":
            training_report,

        "phishtank":
            phishtank_report,

        "tranco":
            tranco_report,

        "exclusions": {
            "phishing_domains_seen_in_training_removed":
                (
                    phishing_training_overlap
                ),

            "legitimate_domains_seen_in_training_removed":
                (
                    legitimate_training_overlap
                ),

            "cross_label_domains_removed_from_both_classes":
                (
                    cross_label_conflict_count
                ),
        },

        "remaining_candidate_domains": {
            "phishing":
                len(
                    phishing_candidates
                ),

            "legitimate":
                len(
                    legitimate_candidates
                ),
        },

        "integrity_checks":
            integrity_report,

        "outputs": {
            "validation": {
                "path":
                    str(
                        validation_path
                    ),

                "sha256":
                    sha256_file(
                        validation_path
                    ),
            },

            "final_test": {
                "path":
                    str(
                        final_path
                    ),

                "sha256":
                    sha256_file(
                        final_path
                    ),
            },

            "manifest": {
                "path":
                    str(
                        manifest_path
                    ),

                "sha256":
                    sha256_file(
                        manifest_path
                    ),
            },
        },

        "important_notes": [
            (
                "The Tranco legitimate "
                "class in this first "
                "URL dataset consists "
                "of root HTTPS URLs. "
                "Before the ultimate "
                "system-level final "
                "experiment, legitimate "
                "URLs should also be "
                "supplemented with links "
                "extracted from legitimate "
                "email/corporate-like "
                "corpora."
            ),

            (
                "Preparing final_test "
                "does not authorize "
                "inspecting or tuning "
                "on its model results. "
                "Use validation first."
            ),
        ],
    }


    report_path.write_text(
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
        "DATASET ГОТОВ"
    )

    print(
        "=" * 72
    )


    print(
        "Validation: "
        f"{len(validation_rows)} "
        "строк "
        f"({args.validation_per_class} "
        "phishing + "
        f"{args.validation_per_class} "
        "legitimate)"
    )


    print(
        "Final test: "
        f"{len(final_rows)} "
        "строк "
        f"({args.final_per_class} "
        "phishing + "
        f"{args.final_per_class} "
        "legitimate)"
    )


    print(
        "Domain overlap "
        "validation/final: "
        f"{integrity_report[
            'registered_domain_overlap_between_splits'
        ]}"
    )


    print(
        "URL overlap "
        "validation/final: "
        f"{integrity_report[
            'exact_url_overlap_between_splits'
        ]}"
    )


    print(
        "Validation file: "
        f"{validation_path}"
    )


    print(
        "Final-test file: "
        f"{final_path}"
    )


    print(
        "Manifest: "
        f"{manifest_path}"
    )


    print(
        "Report: "
        f"{report_path}"
    )


    print(
        "\nВАЖНО: сейчас запускаем "
        "анализатор только на "
        "validation set. "
        "final_test пока не трогаем."
    )


if __name__ == "__main__":
    main()