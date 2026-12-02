from __future__ import annotations

import csv
import json
import math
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

INPUT_PATH = (
    RESULTS_DIR
    / "url_validation_component_telemetry.csv"
)


CURRENT_THRESHOLD = 0.556632


OUTPUT_FIELDS = [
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
    "accuracy",
    "f1",
]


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


def calculate_metrics(
    rows: list[
        dict[str, str]
    ],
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

        probability = float(
            row[
                "ml_probability"
            ]
        )

        predicted = int(
            probability
            >= threshold
        )

        if (
            true_label == 1
            and predicted == 1
        ):
            tp += 1

        elif (
            true_label == 0
            and predicted == 0
        ):
            tn += 1

        elif (
            true_label == 0
            and predicted == 1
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

    accuracy = safe_divide(
        tp + tn,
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

        "accuracy":
            accuracy,

        "f1":
            f1,
    }


def load_rows(
) -> list[
    dict[str, str]
]:

    if not INPUT_PATH.exists():

        raise FileNotFoundError(
            f"Не найден файл: "
            f"{INPUT_PATH}"
        )


    with INPUT_PATH.open(
        "r",
        encoding="utf-8-sig",
        newline="",
    ) as file:

        rows = list(
            csv.DictReader(
                file
            )
        )


    if not rows:

        raise RuntimeError(
            "Telemetry CSV пуст."
        )


    for row in rows:

        if (
            row.get(
                "status"
            )
            != "completed"
        ):

            raise RuntimeError(
                "В telemetry CSV "
                "есть ошибки обработки."
            )


        probability = (
            row.get(
                "ml_probability",
                ""
            )
        )

        if not probability:

            raise RuntimeError(
                "Не для всех строк "
                "сохранена ML probability."
            )


    return rows


def build_thresholds(
) -> list[float]:

    values = {
        CURRENT_THRESHOLD
    }

    # 0.05, 0.06, ... 0.95
    for value in range(
        5,
        96,
    ):

        values.add(
            value / 100.0
        )


    return sorted(
        values
    )


def choose_max_f1(
    rows: list[
        dict[str, Any]
    ],
) -> dict[str, Any]:

    return max(
        rows,

        key=lambda row: (
            (
                row[
                    "f1"
                ]
                if row[
                    "f1"
                ]
                is not None
                else -1
            ),

            (
                row[
                    "recall"
                ]
                if row[
                    "recall"
                ]
                is not None
                else -1
            ),

            -(
                row[
                    "fpr"
                ]
                if row[
                    "fpr"
                ]
                is not None
                else 1
            ),
        ),
    )


def choose_max_recall_with_fpr(
    rows: list[
        dict[str, Any]
    ],
    max_fpr: float,
) -> dict[str, Any] | None:

    candidates = [
        row
        for row in rows

        if (
            row[
                "fpr"
            ]
            is not None

            and row[
                "fpr"
            ]
            <= max_fpr
        )
    ]


    if not candidates:

        return None


    return max(
        candidates,

        key=lambda row: (
            row[
                "recall"
            ],

            (
                row[
                    "f1"
                ]
                if row[
                    "f1"
                ]
                is not None
                else -1
            ),

            (
                row[
                    "precision"
                ]
                if row[
                    "precision"
                ]
                is not None
                else -1
            ),
        ),
    )


def write_csv(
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
        "T5.1 — LOGISTIC REGRESSION "
        "THRESHOLD VALIDATION"
    )

    print(
        "=" * 72
    )


    rows = load_rows()


    print(
        f"\nRows: {len(rows)}"
    )

    print(
        "Проверяем только "
        "ML probability."
    )

    print(
        "URL Analyzer повторно "
        "НЕ запускается."
    )

    print(
        "Рабочий код "
        "НЕ изменяется."
    )

    print(
        "Final test "
        "НЕ используется."
    )


    thresholds = (
        build_thresholds()
    )


    sweep = [
        calculate_metrics(
            rows,
            threshold,
        )

        for threshold
        in thresholds
    ]


    current = min(
        sweep,

        key=lambda row: abs(
            row[
                "threshold"
            ]
            - CURRENT_THRESHOLD
        ),
    )


    maximum_f1 = (
        choose_max_f1(
            sweep
        )
    )


    fpr_10 = (
        choose_max_recall_with_fpr(
            sweep,
            0.10,
        )
    )

    fpr_20 = (
        choose_max_recall_with_fpr(
            sweep,
            0.20,
        )
    )

    fpr_30 = (
        choose_max_recall_with_fpr(
            sweep,
            0.30,
        )
    )


    candidates = [
        (
            "current_model_threshold",
            current,
        ),

        (
            "maximum_ml_f1",
            maximum_f1,
        ),

        (
            "max_recall_fpr_le_10pct",
            fpr_10,
        ),

        (
            "max_recall_fpr_le_20pct",
            fpr_20,
        ),

        (
            "max_recall_fpr_le_30pct",
            fpr_30,
        ),
    ]


    output_csv = (
        RESULTS_DIR
        / "url_ml_threshold_sweep.csv"
    )

    output_json = (
        RESULTS_DIR
        / "url_ml_threshold_validation.json"
    )


    write_csv(
        output_csv,
        sweep,
    )


    report = {
        "experiment_stage":
            "T5.1",

        "created_at_utc":
            datetime.now(
                timezone.utc
            ).isoformat(),

        "rows":
            len(
                rows
            ),

        "current_threshold":
            CURRENT_THRESHOLD,

        "methodology": {
            "object":
                (
                    "Logistic Regression "
                    "raw phishing probability"
                ),

            "thresholds":
                (
                    "0.05–0.95 "
                    "with step 0.01 "
                    "plus exact current "
                    "threshold 0.556632"
                ),

            "important":
                (
                    "This stage evaluates "
                    "the ML component alone. "
                    "It does not yet change "
                    "the final URL risk "
                    "fusion formula."
                ),

            "parameter_changed":
                False,

            "final_test_used":
                False,
        },

        "current":
            current,

        "maximum_f1":
            maximum_f1,

        "max_recall_fpr_le_10pct":
            fpr_10,

        "max_recall_fpr_le_20pct":
            fpr_20,

        "max_recall_fpr_le_30pct":
            fpr_30,
    }


    output_json.write_text(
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
        "CANDIDATES"
    )

    print(
        "=" * 72
    )


    for (
        name,
        row,
    ) in candidates:

        if row is None:
            continue


        print(
            f"\n{name}"
        )

        print(
            "threshold="
            f"{row['threshold']:.6f}"
        )

        print(
            "TP={tp} TN={tn} "
            "FP={fp} FN={fn}".format(
                **row
            )
        )

        print(
            "Recall:    "
            f"{format_percent(
                row[
                    'recall'
                ]
            )}"
        )

        print(
            "FNR:       "
            f"{format_percent(
                row[
                    'fnr'
                ]
            )}"
        )

        print(
            "Precision: "
            f"{format_percent(
                row[
                    'precision'
                ]
            )}"
        )

        print(
            "FPR:       "
            f"{format_percent(
                row[
                    'fpr'
                ]
            )}"
        )

        print(
            "F1:        "
            f"{format_percent(
                row[
                    'f1'
                ]
            )}"
        )


    print(
        "\nFILES"
    )

    print(
        f"Sweep: {output_csv}"
    )

    print(
        f"JSON:  {output_json}"
    )


    print(
        "\nВАЖНО: "
        "это диагностика "
        "самой Logistic Regression."
    )

    print(
        "Новый threshold "
        "пока НЕ выбираем "
        "и рабочий код "
        "НЕ меняем."
    )


if __name__ == "__main__":
    main()