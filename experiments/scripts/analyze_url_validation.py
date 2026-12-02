from __future__ import annotations

import argparse
import csv
import json
import math
import statistics

from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(
    __file__
).resolve().parents[2]

EXPERIMENT_ROOT = (
    PROJECT_ROOT
    / "experiments"
)

RESULTS_DIR = (
    EXPERIMENT_ROOT
    / "results"
)

DEFAULT_INPUT_PATH = (
    RESULTS_DIR
    / "url_validation_current_baseline.csv"
)


CURRENT_SCREENING_THRESHOLD = 25
CURRENT_HIGH_THRESHOLD = 60


REFERENCE = {
    "recall": 0.961,
    "fnr": 0.039,
    "precision": 0.965,
    "fdr": 0.035,
    "f1": 0.963,
}


SWEEP_FIELDS = [
    "threshold",
    "tp",
    "tn",
    "fp",
    "fn",
    "recall",
    "fnr",
    "precision",
    "fdr",
    "fpr",
    "specificity",
    "accuracy",
    "f1",
    "positive_rate",
]


COMPONENT_FIELDS = [
    "final_score",
    "heuristic_score",
    "ml_probability",
    "ml_score",
    "ml_threshold",
    "ti_score",
    "trust_adjustment",
]


def as_float(
    value: Any,
) -> float | None:
    if value is None:
        return None

    text = str(
        value
    ).strip()

    if not text:
        return None

    try:
        result = float(
            text
        )
    except (
        TypeError,
        ValueError,
    ):
        return None

    if not math.isfinite(
        result
    ):
        return None

    return result


def safe_divide(
    numerator: float,
    denominator: float,
) -> float | None:
    if denominator == 0:
        return None

    return (
        numerator
        / denominator
    )


def format_percent(
    value: float | None,
) -> str:
    if value is None:
        return "—"

    return (
        f"{value * 100:.2f}%"
    )


def format_number(
    value: float | None,
    digits: int = 2,
) -> str:
    if value is None:
        return "—"

    return (
        f"{value:.{digits}f}"
    )


def load_rows(
    path: Path,
) -> tuple[
    list[dict[str, str]],
    list[str],
]:
    if not path.exists():
        raise FileNotFoundError(
            "Не найден baseline CSV: "
            f"{path}"
        )

    with path.open(
        "r",
        encoding="utf-8-sig",
        newline="",
    ) as file:
        reader = csv.DictReader(
            file
        )

        fieldnames = list(
            reader.fieldnames
            or []
        )

        required = {
            "sample_id",
            "true_label",
            "label",
            "status",
            "final_score",
            "evidence_codes",
        }

        missing = (
            required
            - set(
                fieldnames
            )
        )

        if missing:
            raise ValueError(
                "Baseline CSV "
                "не содержит поля: "
                + ", ".join(
                    sorted(
                        missing
                    )
                )
            )

        rows = list(
            reader
        )

    if not rows:
        raise ValueError(
            "Baseline CSV пуст."
        )

    errors = [
        row
        for row in rows
        if (
            row.get(
                "status"
            )
            != "completed"
        )
    ]

    if errors:
        raise RuntimeError(
            "В baseline CSV есть "
            f"{len(errors)} ошибок "
            "обработки. Сначала "
            "нужно разобраться "
            "с техническими ошибками."
        )

    for row in rows:
        score = as_float(
            row.get(
                "final_score"
            )
        )

        if score is None:
            raise RuntimeError(
                "У объекта "
                f"{row.get('sample_id')} "
                "нет final_score."
            )

        label_text = str(
            row.get(
                "label",
                ""
            )
        ).strip()

        if label_text not in {
            "0",
            "1",
        }:
            raise RuntimeError(
                "Некорректная label "
                "у объекта "
                f"{row.get('sample_id')}: "
                f"{label_text}"
            )

    return (
        rows,
        fieldnames,
    )


def compute_metrics(
    rows: list[
        dict[str, str]
    ],
    *,
    threshold: float,
) -> dict[str, Any]:
    tp = 0
    tn = 0
    fp = 0
    fn = 0

    for row in rows:
        true_label = int(
            row[
                "label"
            ]
        )

        score = float(
            row[
                "final_score"
            ]
        )

        prediction = int(
            score
            >= threshold
        )

        if (
            true_label == 1
            and prediction == 1
        ):
            tp += 1

        elif (
            true_label == 0
            and prediction == 0
        ):
            tn += 1

        elif (
            true_label == 0
            and prediction == 1
        ):
            fp += 1

        else:
            fn += 1

    recall = safe_divide(
        tp,
        tp + fn,
    )

    fnr = safe_divide(
        fn,
        tp + fn,
    )

    precision = safe_divide(
        tp,
        tp + fp,
    )

    fdr = safe_divide(
        fp,
        tp + fp,
    )

    fpr = safe_divide(
        fp,
        fp + tn,
    )

    specificity = safe_divide(
        tn,
        tn + fp,
    )

    accuracy = safe_divide(
        tp + tn,
        tp + tn + fp + fn,
    )

    positive_rate = safe_divide(
        tp + fp,
        tp + tn + fp + fn,
    )

    if (
        precision is None
        or recall is None
        or (
            precision
            + recall
        )
        == 0
    ):
        f1 = None
    else:
        f1 = (
            2
            * precision
            * recall
            / (
                precision
                + recall
            )
        )

    return {
        "threshold":
            threshold,

        "tp":
            tp,

        "tn":
            tn,

        "fp":
            fp,

        "fn":
            fn,

        "recall":
            recall,

        "fnr":
            fnr,

        "precision":
            precision,

        "fdr":
            fdr,

        "fpr":
            fpr,

        "specificity":
            specificity,

        "accuracy":
            accuracy,

        "f1":
            f1,

        "positive_rate":
            positive_rate,
    }


def build_threshold_sweep(
    rows: list[
        dict[str, str]
    ],
) -> list[
    dict[str, Any]
]:
    return [
        compute_metrics(
            rows,
            threshold=threshold,
        )
        for threshold
        in range(
            0,
            101,
        )
    ]


def metric_value(
    row: dict[str, Any],
    name: str,
) -> float:
    value = row.get(
        name
    )

    if value is None:
        return -1.0

    return float(
        value
    )


def choose_best_f1(
    sweep: list[
        dict[str, Any]
    ],
) -> dict[str, Any]:
    return max(
        sweep,

        key=lambda row: (
            metric_value(
                row,
                "f1",
            ),

            metric_value(
                row,
                "recall",
            ),

            -metric_value(
                row,
                "fpr",
            ),

            float(
                row[
                    "threshold"
                ]
            ),
        ),
    )


def choose_recall_under_fpr(
    sweep: list[
        dict[str, Any]
    ],
    *,
    max_fpr: float,
) -> dict[str, Any] | None:
    candidates = [
        row
        for row in sweep
        if (
            row.get(
                "fpr"
            )
            is not None

            and float(
                row[
                    "fpr"
                ]
            )
            <= max_fpr
        )
    ]

    if not candidates:
        return None

    return max(
        candidates,

        key=lambda row: (
            metric_value(
                row,
                "recall",
            ),

            metric_value(
                row,
                "f1",
            ),

            metric_value(
                row,
                "precision",
            ),

            -metric_value(
                row,
                "fpr",
            ),
        ),
    )


def build_pareto_frontier(
    sweep: list[
        dict[str, Any]
    ],
) -> list[
    dict[str, Any]
]:
    """
    Pareto-критерии:
    - Recall больше — лучше;
    - FPR меньше — лучше.

    Порог считается dominated,
    если существует другой порог,
    который не хуже по обоим
    показателям и строго лучше
    хотя бы по одному.
    """

    frontier: list[
        dict[str, Any]
    ] = []

    valid = [
        row
        for row in sweep
        if (
            row.get(
                "recall"
            )
            is not None

            and row.get(
                "fpr"
            )
            is not None
        )
    ]

    for candidate in valid:
        candidate_recall = float(
            candidate[
                "recall"
            ]
        )

        candidate_fpr = float(
            candidate[
                "fpr"
            ]
        )

        dominated = False

        for other in valid:
            if (
                other is candidate
            ):
                continue

            other_recall = float(
                other[
                    "recall"
                ]
            )

            other_fpr = float(
                other[
                    "fpr"
                ]
            )

            no_worse = (
                other_recall
                >= candidate_recall

                and other_fpr
                <= candidate_fpr
            )

            strictly_better = (
                other_recall
                > candidate_recall

                or other_fpr
                < candidate_fpr
            )

            if (
                no_worse
                and strictly_better
            ):
                dominated = True
                break

        if not dominated:
            frontier.append(
                candidate
            )

    return sorted(
        frontier,
        key=lambda row: (
            float(
                row[
                    "threshold"
                ]
            )
        ),
    )


def classify_case(
    row: dict[str, str],
    *,
    threshold: float,
) -> str:
    true_label = int(
        row[
            "label"
        ]
    )

    score = float(
        row[
            "final_score"
        ]
    )

    prediction = int(
        score
        >= threshold
    )

    if (
        true_label == 1
        and prediction == 1
    ):
        return "TP"

    if (
        true_label == 0
        and prediction == 0
    ):
        return "TN"

    if (
        true_label == 0
        and prediction == 1
    ):
        return "FP"

    return "FN"


def percentile(
    values: list[float],
    fraction: float,
) -> float | None:
    if not values:
        return None

    ordered = sorted(
        values
    )

    if len(
        ordered
    ) == 1:
        return ordered[0]

    position = (
        len(
            ordered
        )
        - 1
    ) * fraction

    lower = math.floor(
        position
    )

    upper = math.ceil(
        position
    )

    if lower == upper:
        return ordered[
            lower
        ]

    weight = (
        position
        - lower
    )

    return (
        ordered[
            lower
        ]
        * (
            1.0
            - weight
        )
        + ordered[
            upper
        ]
        * weight
    )


def numeric_summary(
    rows: list[
        dict[str, str]
    ],
    field: str,
) -> dict[str, Any]:
    values = [
        value
        for row in rows
        if (
            value :=
            as_float(
                row.get(
                    field
                )
            )
        )
        is not None
    ]

    if not values:
        return {
            "available":
                0,

            "missing":
                len(
                    rows
                ),

            "mean":
                None,

            "median":
                None,

            "min":
                None,

            "p25":
                None,

            "p75":
                None,

            "max":
                None,
        }

    return {
        "available":
            len(
                values
            ),

        "missing":
            len(
                rows
            )
            - len(
                values
            ),

        "mean":
            statistics.fmean(
                values
            ),

        "median":
            statistics.median(
                values
            ),

        "min":
            min(
                values
            ),

        "p25":
            percentile(
                values,
                0.25,
            ),

        "p75":
            percentile(
                values,
                0.75,
            ),

        "max":
            max(
                values
            ),
    }


def evidence_counter(
    rows: list[
        dict[str, str]
    ],
) -> Counter[str]:
    counter: Counter[
        str
    ] = Counter()

    for row in rows:
        raw = str(
            row.get(
                "evidence_codes",
                "",
            )
        ).strip()

        if not raw:
            continue

        for code in raw.split(
            "|"
        ):
            code = (
                code
                .strip()
            )

            if code:
                counter[
                    code
                ] += 1

    return counter


def build_error_analysis(
    rows: list[
        dict[str, str]
    ],
    *,
    threshold: float,
) -> dict[str, Any]:
    groups: dict[
        str,
        list[
            dict[str, str]
        ],
    ] = {
        "TP": [],
        "TN": [],
        "FP": [],
        "FN": [],
    }

    for row in rows:
        groups[
            classify_case(
                row,
                threshold=threshold,
            )
        ].append(
            row
        )

    result: dict[
        str,
        Any,
    ] = {}

    for name, group_rows in (
        groups.items()
    ):
        component_summary = {
            field:
                numeric_summary(
                    group_rows,
                    field,
                )
            for field
            in COMPONENT_FIELDS
        }

        evidence = (
            evidence_counter(
                group_rows
            )
        )

        result[
            name
        ] = {
            "count":
                len(
                    group_rows
                ),

            "components":
                component_summary,

            "top_evidence":
                [
                    {
                        "code":
                            code,

                        "count":
                            count,
                    }
                    for (
                        code,
                        count,
                    )
                    in evidence.most_common(
                        20
                    )
                ],
        }

    return result


def build_band_distribution(
    rows: list[
        dict[str, str]
    ],
) -> dict[str, Any]:
    result = {
        "low_0_24": {
            "phishing": 0,
            "legitimate": 0,
        },

        "medium_25_59": {
            "phishing": 0,
            "legitimate": 0,
        },

        "high_60_100": {
            "phishing": 0,
            "legitimate": 0,
        },
    }

    for row in rows:
        score = float(
            row[
                "final_score"
            ]
        )

        label = str(
            row[
                "true_label"
            ]
        )

        if score < 25:
            band = (
                "low_0_24"
            )

        elif score < 60:
            band = (
                "medium_25_59"
            )

        else:
            band = (
                "high_60_100"
            )

        result[
            band
        ][
            label
        ] += 1

    return result


def compare_to_reference(
    row: dict[str, Any],
) -> dict[str, Any]:
    result: dict[
        str,
        Any,
    ] = {}

    for metric in (
        "recall",
        "fnr",
        "precision",
        "fdr",
        "f1",
    ):
        actual = row.get(
            metric
        )

        reference = (
            REFERENCE[
                metric
            ]
        )

        result[
            metric
        ] = {
            "actual":
                actual,

            "reference":
                reference,

            "delta_percentage_points":
                (
                    None
                    if actual is None
                    else (
                        float(
                            actual
                        )
                        - reference
                    )
                    * 100.0
                ),
        }

    return result


def write_sweep_csv(
    path: Path,
    rows: list[
        dict[str, Any]
    ],
) -> None:
    with path.open(
        "w",
        encoding="utf-8-sig",
        newline="",
    ) as file:
        writer = csv.DictWriter(
            file,
            fieldnames=(
                SWEEP_FIELDS
            ),
        )

        writer.writeheader()

        writer.writerows(
            rows
        )


def write_error_cases(
    path: Path,
    rows: list[
        dict[str, str]
    ],
    original_fields: list[str],
    *,
    threshold: float,
) -> None:
    output_fields = (
        [
            "error_type_at_threshold",
            "threshold_used",
        ]
        + original_fields
    )

    error_rows: list[
        dict[str, Any]
    ] = []

    for row in rows:
        case_type = classify_case(
            row,
            threshold=threshold,
        )

        if case_type not in {
            "FP",
            "FN",
        }:
            continue

        output = {
            "error_type_at_threshold":
                case_type,

            "threshold_used":
                threshold,

            **row,
        }

        error_rows.append(
            output
        )

    error_rows.sort(
        key=lambda row: (
            row[
                "error_type_at_threshold"
            ],

            -float(
                row[
                    "final_score"
                ]
            )
            if (
                row[
                    "error_type_at_threshold"
                ]
                == "FP"
            )
            else float(
                row[
                    "final_score"
                ]
            ),
        )
    )

    with path.open(
        "w",
        encoding="utf-8-sig",
        newline="",
    ) as file:
        writer = csv.DictWriter(
            file,
            fieldnames=(
                output_fields
            ),
            extrasaction="ignore",
        )

        writer.writeheader()

        writer.writerows(
            error_rows
        )


def add_candidate(
    result: list[
        dict[str, Any]
    ],
    seen: set[float],
    *,
    name: str,
    row: dict[str, Any] | None,
) -> None:
    if row is None:
        return

    threshold = float(
        row[
            "threshold"
        ]
    )

    key = (
        name,
        threshold,
    )

    # Разные правила выбора могут
    # дать один и тот же threshold.
    # Это полезно видеть, поэтому
    # не удаляем кандидата только
    # из-за одинакового threshold.
    result.append(
        {
            "selection_rule":
                name,

            **row,
        }
    )


def build_candidates(
    sweep: list[
        dict[str, Any]
    ],
) -> list[
    dict[str, Any]
]:
    by_threshold = {
        int(
            row[
                "threshold"
            ]
        ):
            row
        for row in sweep
    }

    candidates: list[
        dict[str, Any]
    ] = []

    dummy_seen: set[
        float
    ] = set()

    add_candidate(
        candidates,
        dummy_seen,

        name=(
            "current_screening_25"
        ),

        row=(
            by_threshold[
                25
            ]
        ),
    )

    add_candidate(
        candidates,
        dummy_seen,

        name=(
            "current_high_60"
        ),

        row=(
            by_threshold[
                60
            ]
        ),
    )

    add_candidate(
        candidates,
        dummy_seen,

        name=(
            "maximum_f1"
        ),

        row=(
            choose_best_f1(
                sweep
            )
        ),
    )

    for max_fpr in (
        0.10,
        0.20,
        0.30,
    ):
        add_candidate(
            candidates,
            dummy_seen,

            name=(
                "max_recall_with_"
                f"fpr_le_{int(max_fpr * 100)}"
                "pct"
            ),

            row=(
                choose_recall_under_fpr(
                    sweep,

                    max_fpr=max_fpr,
                )
            ),
        )

    return candidates


def write_markdown(
    path: Path,
    *,
    current_25: dict[str, Any],
    current_60: dict[str, Any],
    candidates: list[
        dict[str, Any]
    ],
    pareto: list[
        dict[str, Any]
    ],
    bands: dict[str, Any],
    error_analysis: dict[str, Any],
) -> None:
    lines: list[str] = []

    lines.append(
        "# T4.2 — URL threshold "
        "sensitivity and error analysis"
    )

    lines.append(
        ""
    )

    lines.append(
        "Рабочий URL Analyzer "
        "на этом этапе повторно "
        "не запускался. Анализируются "
        "сохранённые результаты "
        "validation baseline."
    )

    lines.append(
        ""
    )

    lines.append(
        "## Исходные точки"
    )

    lines.append(
        ""
    )

    lines.append(
        "| Threshold | TP | TN | FP | FN | "
        "Recall | Precision | FPR | F1 |"
    )

    lines.append(
        "|---:|---:|---:|---:|---:|"
        "---:|---:|---:|---:|"
    )

    for row in (
        current_25,
        current_60,
    ):
        lines.append(
            "| "
            f"{int(row['threshold'])}"
            " | "
            f"{row['tp']}"
            " | "
            f"{row['tn']}"
            " | "
            f"{row['fp']}"
            " | "
            f"{row['fn']}"
            " | "
            f"{format_percent(
                row['recall']
            )}"
            " | "
            f"{format_percent(
                row['precision']
            )}"
            " | "
            f"{format_percent(
                row['fpr']
            )}"
            " | "
            f"{format_percent(
                row['f1']
            )}"
            " |"
        )

    lines.append(
        ""
    )

    lines.append(
        "## Автоматически найденные "
        "кандидаты"
    )

    lines.append(
        ""
    )

    lines.append(
        "| Правило отбора | Threshold | "
        "Recall | Precision | FPR | F1 | "
        "FN | FP |"
    )

    lines.append(
        "|---|---:|---:|---:|---:|---:|---:|---:|"
    )

    for row in candidates:
        lines.append(
            "| "
            f"{row['selection_rule']}"
            " | "
            f"{int(row['threshold'])}"
            " | "
            f"{format_percent(
                row['recall']
            )}"
            " | "
            f"{format_percent(
                row['precision']
            )}"
            " | "
            f"{format_percent(
                row['fpr']
            )}"
            " | "
            f"{format_percent(
                row['f1']
            )}"
            " | "
            f"{row['fn']}"
            " | "
            f"{row['fp']}"
            " |"
        )

    lines.append(
        ""
    )

    lines.append(
        "> Эти строки являются "
        "кандидатами для анализа, "
        "а не автоматически выбранной "
        "финальной конфигурацией."
    )

    lines.append(
        ""
    )

    lines.append(
        "## Распределение по "
        "текущим risk bands"
    )

    lines.append(
        ""
    )

    lines.append(
        "| Band | Phishing | Legitimate |"
    )

    lines.append(
        "|---|---:|---:|"
    )

    for (
        band_name,
        values,
    ) in bands.items():
        lines.append(
            "| "
            f"{band_name}"
            " | "
            f"{values['phishing']}"
            " | "
            f"{values['legitimate']}"
            " |"
        )

    lines.append(
        ""
    )

    lines.append(
        "## Ошибки при threshold=25"
    )

    lines.append(
        ""
    )

    lines.append(
        f"- False Positive: "
        f"{error_analysis['FP']['count']}"
    )

    lines.append(
        f"- False Negative: "
        f"{error_analysis['FN']['count']}"
    )

    lines.append(
        ""
    )

    lines.append(
        "### Компонентные медианы"
    )

    lines.append(
        ""
    )

    lines.append(
        "| Группа | Final | Heuristic | "
        "ML probability | ML score | TI | Trust |"
    )

    lines.append(
        "|---|---:|---:|---:|---:|---:|---:|"
    )

    for group in (
        "TP",
        "TN",
        "FP",
        "FN",
    ):
        components = (
            error_analysis[
                group
            ][
                "components"
            ]
        )

        lines.append(
            "| "
            f"{group}"
            " | "
            f"{format_number(
                components[
                    'final_score'
                ][
                    'median'
                ]
            )}"
            " | "
            f"{format_number(
                components[
                    'heuristic_score'
                ][
                    'median'
                ]
            )}"
            " | "
            f"{format_number(
                components[
                    'ml_probability'
                ][
                    'median'
                ],
                4,
            )}"
            " | "
            f"{format_number(
                components[
                    'ml_score'
                ][
                    'median'
                ]
            )}"
            " | "
            f"{format_number(
                components[
                    'ti_score'
                ][
                    'median'
                ]
            )}"
            " | "
            f"{format_number(
                components[
                    'trust_adjustment'
                ][
                    'median'
                ]
            )}"
            " |"
        )

    lines.append(
        ""
    )

    lines.append(
        "## Pareto frontier "
        "(Recall ↑, FPR ↓)"
    )

    lines.append(
        ""
    )

    lines.append(
        "| Threshold | Recall | FPR | "
        "Precision | F1 |"
    )

    lines.append(
        "|---:|---:|---:|---:|---:|"
    )

    for row in pareto:
        lines.append(
            "| "
            f"{int(row['threshold'])}"
            " | "
            f"{format_percent(
                row['recall']
            )}"
            " | "
            f"{format_percent(
                row['fpr']
            )}"
            " | "
            f"{format_percent(
                row['precision']
            )}"
            " | "
            f"{format_percent(
                row['f1']
            )}"
            " |"
        )

    path.write_text(
        "\n".join(
            lines
        ),
        encoding="utf-8",
    )


def parse_args(
) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "T4.2: threshold sweep "
            "и error analysis "
            "для сохранённого URL "
            "validation baseline."
        )
    )

    parser.add_argument(
        "--input",
        type=Path,
        default=(
            DEFAULT_INPUT_PATH
        ),
    )

    return parser.parse_args()


def main() -> None:
    args = parse_args()

    RESULTS_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    print(
        "=" * 72
    )

    print(
        "T4.2 — URL THRESHOLD "
        "SENSITIVITY + ERROR ANALYSIS"
    )

    print(
        "=" * 72
    )

    print(
        "\nURL Analyzer повторно "
        "НЕ запускается."
    )

    print(
        "Используем только "
        "сохранённые validation "
        "scores."
    )

    (
        rows,
        original_fields,
    ) = load_rows(
        args.input
    )

    label_counts = Counter(
        row[
            "true_label"
        ]
        for row in rows
    )

    print(
        "\nRows: "
        f"{len(rows)}"
    )

    print(
        "Labels: "
        f"{dict(label_counts)}"
    )

    sweep = (
        build_threshold_sweep(
            rows
        )
    )

    by_threshold = {
        int(
            row[
                "threshold"
            ]
        ):
            row
        for row in sweep
    }

    current_25 = (
        by_threshold[
            CURRENT_SCREENING_THRESHOLD
        ]
    )

    current_60 = (
        by_threshold[
            CURRENT_HIGH_THRESHOLD
        ]
    )

    candidates = (
        build_candidates(
            sweep
        )
    )

    pareto = (
        build_pareto_frontier(
            sweep
        )
    )

    bands = (
        build_band_distribution(
            rows
        )
    )

    error_analysis = (
        build_error_analysis(
            rows,
            threshold=(
                CURRENT_SCREENING_THRESHOLD
            ),
        )
    )

    sweep_path = (
        RESULTS_DIR
        / "url_validation_threshold_sweep.csv"
    )

    errors_path = (
        RESULTS_DIR
        / "url_validation_error_cases_t25.csv"
    )

    json_path = (
        RESULTS_DIR
        / "url_validation_analysis.json"
    )

    markdown_path = (
        RESULTS_DIR
        / "url_validation_analysis_summary.md"
    )

    write_sweep_csv(
        sweep_path,
        sweep,
    )

    write_error_cases(
        errors_path,
        rows,
        original_fields,
        threshold=(
            CURRENT_SCREENING_THRESHOLD
        ),
    )

    report = {
        "experiment_stage":
            "T4.2",

        "created_at_utc":
            datetime.now(
                timezone.utc
            ).isoformat(),

        "input":
            str(
                args.input
            ),

        "rows":
            len(
                rows
            ),

        "label_counts":
            dict(
                label_counts
            ),

        "methodology": {
            "threshold_sweep":
                (
                    "Integer thresholds "
                    "from 0 to 100."
                ),

            "selection_priority":
                (
                    "Candidates are "
                    "reported, not "
                    "automatically adopted. "
                    "Security interpretation "
                    "prioritizes Recall/FNR "
                    "while controlling FPR "
                    "and Precision."
                ),

            "error_analysis_threshold":
                25,

            "pareto_objectives":
                {
                    "maximize":
                        "Recall",

                    "minimize":
                        "FPR",
                },

            "final_test_used":
                False,
        },

        "current_threshold_25":
            current_25,

        "current_threshold_60":
            current_60,

        "candidates":
            candidates,

        "pareto_frontier":
            pareto,

        "risk_band_distribution":
            bands,

        "error_analysis_threshold_25":
            error_analysis,

        "reference_context_only": {
            "values":
                REFERENCE,

            "current_threshold_25_comparison":
                compare_to_reference(
                    current_25
                ),

            "note":
                (
                    "External published "
                    "reference values are "
                    "reported for context. "
                    "They are not used as "
                    "a target function for "
                    "threshold selection."
                ),
        },
    }

    json_path.write_text(
        json.dumps(
            report,
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    write_markdown(
        markdown_path,

        current_25=current_25,

        current_60=current_60,

        candidates=candidates,

        pareto=pareto,

        bands=bands,

        error_analysis=(
            error_analysis
        ),
    )

    print(
        "\n"
        + "=" * 72
    )

    print(
        "ТЕКУЩИЕ КОНТРОЛЬНЫЕ ТОЧКИ"
    )

    print(
        "=" * 72
    )

    for row in (
        current_25,
        current_60,
    ):
        print(
            "\nThreshold "
            f"{int(row['threshold'])}"
        )

        print(
            f"TP={row['tp']} "
            f"TN={row['tn']} "
            f"FP={row['fp']} "
            f"FN={row['fn']}"
        )

        print(
            "Recall:    "
            f"{format_percent(
                row['recall']
            )}"
        )

        print(
            "Precision: "
            f"{format_percent(
                row['precision']
            )}"
        )

        print(
            "FPR:       "
            f"{format_percent(
                row['fpr']
            )}"
        )

        print(
            "F1:        "
            f"{format_percent(
                row['f1']
            )}"
        )

    print(
        "\n"
        + "=" * 72
    )

    print(
        "КАНДИДАТЫ"
    )

    print(
        "=" * 72
    )

    for row in candidates:
        print(
            "\n"
            f"{row['selection_rule']}"
        )

        print(
            "threshold="
            f"{int(row['threshold'])} "
            "| Recall="
            f"{format_percent(
                row['recall']
            )} "
            "| Precision="
            f"{format_percent(
                row['precision']
            )} "
            "| FPR="
            f"{format_percent(
                row['fpr']
            )} "
            "| F1="
            f"{format_percent(
                row['f1']
            )} "
            "| FN="
            f"{row['fn']} "
            "| FP="
            f"{row['fp']}"
        )

    print(
        "\n"
        + "=" * 72
    )

    print(
        "ERROR ANALYSIS @ 25"
    )

    print(
        "=" * 72
    )

    print(
        "FP: "
        f"{error_analysis[
            'FP'
        ][
            'count'
        ]}"
    )

    print(
        "FN: "
        f"{error_analysis[
            'FN'
        ][
            'count'
        ]}"
    )

    for group in (
        "FP",
        "FN",
    ):
        print(
            f"\n{group} "
            "component medians:"
        )

        components = (
            error_analysis[
                group
            ][
                "components"
            ]
        )

        for field in (
            COMPONENT_FIELDS
        ):
            summary = (
                components[
                    field
                ]
            )

            print(
                f"  {field}: "
                f"{format_number(
                    summary[
                        'median'
                    ],
                    4,
                )} "
                f"(available="
                f"{summary[
                    'available'
                ]})"
            )

        top_evidence = (
            error_analysis[
                group
            ][
                "top_evidence"
            ][
                :10
            ]
        )

        if top_evidence:
            print(
                "  top evidence:"
            )

            for item in (
                top_evidence
            ):
                print(
                    "    "
                    f"{item['code']}: "
                    f"{item['count']}"
                )

    print(
        "\nPareto thresholds: "
        + ", ".join(
            str(
                int(
                    row[
                        "threshold"
                    ]
                )
            )
            for row
            in pareto
        )
    )

    print(
        "\nFILES"
    )

    print(
        "Sweep:   "
        f"{sweep_path}"
    )

    print(
        "Errors:  "
        f"{errors_path}"
    )

    print(
        "JSON:    "
        f"{json_path}"
    )

    print(
        "Summary: "
        f"{markdown_path}"
    )

    print(
        "\nВАЖНО: ни один "
        "кандидат пока не считается "
        "выбранным параметром."
    )

    print(
        "Сначала интерпретируем "
        "threshold sweep и FP/FN."
    )


if __name__ == "__main__":
    main()