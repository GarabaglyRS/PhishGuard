from __future__ import annotations

import csv
import json
import math
import sys

from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(
    __file__
).resolve().parents[2]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(
        0,
        str(PROJECT_ROOT),
    )


from app.analyzers.url.analyzer import (  # noqa: E402
    remove_duplicate_identity_signals,
)

from app.analyzers.url.domain_impersonation import (  # noqa: E402
    evaluate_domain_impersonation,
)

from app.analyzers.url.heuristics import (  # noqa: E402
    evaluate_url_heuristics,
)

from app.analyzers.url.normalizer import (  # noqa: E402
    normalize_url,
)

from app.analyzers.url.trust_lists import (  # noqa: E402
    find_trust_match,
)


EXPERIMENT_ROOT = (
    PROJECT_ROOT
    / "experiments"
)

TELEMETRY_PATH = (
    EXPERIMENT_ROOT
    / "results"
    / "url_validation_component_telemetry.csv"
)

VALIDATION_PATH = (
    EXPERIMENT_ROOT
    / "data"
    / "prepared"
    / "url_validation.csv"
)

RESULTS_DIR = (
    EXPERIMENT_ROOT
    / "results"
)


CURRENT_ML_THRESHOLD = 0.556632

CURRENT_WEIGHTS = (
    0.25,
    0.55,
    0.20,
)

CURRENT_SCREENING_THRESHOLD = 25

HIGH_SEVERITY_TRUST_CAP = -5


OUTPUT_FIELDS = [
    "ml_threshold",
    "w_heuristic",
    "w_ml",
    "w_ti",
    "screening_threshold",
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


@dataclass(
    frozen=True
)
class Sample:
    sample_id: str
    label: int

    heuristic_score: int
    ml_probability: float

    ti_score: int | None
    ti_matched: bool

    trust_base_adjustment: int | None
    has_high_severity_evidence: bool

    baseline_score: int


def clamp_score(
    score: float,
) -> int:
    return max(
        0,
        min(
            round(
                score
            ),
            100,
        ),
    )


def calculate_ml_risk(
    probability: float,
    threshold: float,
) -> float:
    probability = max(
        0.0,
        min(
            float(
                probability
            ),
            1.0,
        ),
    )

    threshold = max(
        0.01,
        min(
            float(
                threshold
            ),
            0.99,
        ),
    )

    if probability <= threshold:
        return 0.0

    return (
        (
            probability
            - threshold
        )
        /
        (
            1.0
            - threshold
        )
        * 100.0
    )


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


def parse_bool(
    value: Any,
) -> bool:
    return (
        str(
            value
        )
        .strip()
        .lower()
        in {
            "1",
            "true",
            "yes",
        }
    )


def load_csv(
    path: Path,
) -> list[
    dict[str, str]
]:
    if not path.exists():
        raise FileNotFoundError(
            f"Не найден файл: {path}"
        )

    with path.open(
        "r",
        encoding="utf-8-sig",
        newline="",
    ) as file:
        return list(
            csv.DictReader(
                file
            )
        )


def build_samples(
) -> list[
    Sample
]:
    telemetry_rows = (
        load_csv(
            TELEMETRY_PATH
        )
    )

    validation_rows = (
        load_csv(
            VALIDATION_PATH
        )
    )

    validation_by_id = {
        row[
            "sample_id"
        ]:
            row

        for row
        in validation_rows
    }

    samples: list[
        Sample
    ] = []

    for row in telemetry_rows:
        if (
            row.get(
                "status"
            )
            != "completed"
        ):
            raise RuntimeError(
                "Telemetry содержит "
                "ошибки обработки."
            )

        sample_id = (
            row[
                "sample_id"
            ]
        )

        source_row = (
            validation_by_id.get(
                sample_id
            )
        )

        if source_row is None:
            raise RuntimeError(
                "Нет исходного URL "
                f"для {sample_id}."
            )

        probability_text = str(
            row.get(
                "ml_probability",
                "",
            )
        ).strip()

        if not probability_text:
            raise RuntimeError(
                "У объекта "
                f"{sample_id} "
                "отсутствует "
                "ML probability."
            )

        raw_url = (
            source_row[
                "url"
            ]
        )

        normalized = (
            normalize_url(
                raw_url
            )
        )

        structural = (
            evaluate_url_heuristics(
                normalized
            )
        )

        impersonation = (
            evaluate_domain_impersonation(
                normalized
            )
        )

        structural = (
            remove_duplicate_identity_signals(
                structural_evidence=(
                    structural
                ),
                impersonation_evidence=(
                    impersonation
                ),
            )
        )

        evidence = [
            *structural,
            *impersonation,
        ]

        has_high = any(
            item.severity
            == "high"

            for item
            in evidence
        )

        ti_matched = (
            parse_bool(
                row.get(
                    "ti_matched"
                )
            )
        )

        trust_base: int | None = None

        if not ti_matched:
            trust_match = (
                find_trust_match(
                    normalized
                )
            )

            if (
                trust_match
                is not None
            ):
                trust_base = int(
                    trust_match
                    .suggested_adjustment
                )

        ti_text = str(
            row.get(
                "ti_risk_score",
                "",
            )
        ).strip()

        ti_score = (
            int(
                round(
                    float(
                        ti_text
                    )
                )
            )

            if ti_text

            else None
        )

        samples.append(
            Sample(
                sample_id=(
                    sample_id
                ),

                label=int(
                    row[
                        "label"
                    ]
                ),

                heuristic_score=int(
                    round(
                        float(
                            row[
                                "heuristic_score"
                            ]
                        )
                    )
                ),

                ml_probability=float(
                    probability_text
                ),

                ti_score=(
                    ti_score
                ),

                ti_matched=(
                    ti_matched
                ),

                trust_base_adjustment=(
                    trust_base
                ),

                has_high_severity_evidence=(
                    has_high
                ),

                baseline_score=int(
                    round(
                        float(
                            row[
                                "rerun_score"
                            ]
                        )
                    )
                ),
            )
        )

    return samples


def calculate_candidate_score(
    sample: Sample,
    *,
    ml_threshold: float,
    w_h: float,
    w_ml: float,
    w_ti: float,
) -> int:
    h = clamp_score(
        sample.heuristic_score
    )

    m = calculate_ml_risk(
        sample.ml_probability,
        ml_threshold,
    )

    weighted_sum = (
        h * w_h
        + m * w_ml
    )

    available_weight = (
        w_h
        + w_ml
    )

    minimum_score = h

    if sample.ti_score is not None:
        t = clamp_score(
            sample.ti_score
        )

        weighted_sum += (
            t * w_ti
        )

        available_weight += (
            w_ti
        )

        minimum_score = max(
            minimum_score,
            t,
        )

    weighted_score = (
        weighted_sum
        / available_weight
    )

    pretrust = (
        clamp_score(
            max(
                minimum_score,
                weighted_score,
            )
        )
    )

    adjustment = 0

    if (
        sample
        .trust_base_adjustment
        is not None

        and not sample.ti_matched
    ):
        policy_adjustment = (
            sample
            .trust_base_adjustment
        )

        if (
            sample
            .has_high_severity_evidence
        ):
            policy_adjustment = max(
                policy_adjustment,
                HIGH_SEVERITY_TRUST_CAP,
            )

        adjustment = max(
            policy_adjustment,
            -pretrust,
        )

    return max(
        0,
        min(
            pretrust
            + adjustment,
            100,
        ),
    )


def metrics_from_scores(
    samples: list[
        Sample
    ],
    scores: list[
        int
    ],
    screening_threshold: int,
) -> dict[str, Any]:
    tp = 0
    tn = 0
    fp = 0
    fn = 0

    for (
        sample,
        score,
    ) in zip(
        samples,
        scores,
        strict=True,
    ):
        predicted = int(
            score
            >= screening_threshold
        )

        if (
            sample.label == 1
            and predicted == 1
        ):
            tp += 1

        elif (
            sample.label == 0
            and predicted == 0
        ):
            tn += 1

        elif (
            sample.label == 0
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


def build_weight_configs(
) -> list[
    tuple[
        float,
        float,
        float,
    ]
]:
    configs: set[
        tuple[
            float,
            float,
            float,
        ]
    ] = {
        CURRENT_WEIGHTS
    }

    # Ограниченный coarse grid.
    #
    # Веса положительные,
    # сумма равна 1.
    # Основная сетка — шаг 0.10.

    for h_i in range(
        1,
        9,
    ):
        for ml_i in range(
            1,
            9,
        ):
            ti_i = (
                10
                - h_i
                - ml_i
            )

            if (
                ti_i < 1
                or ti_i > 8
            ):
                continue

            configs.add(
                (
                    h_i / 10.0,
                    ml_i / 10.0,
                    ti_i / 10.0,
                )
            )

    return sorted(
        configs
    )


def build_ml_thresholds(
) -> list[
    float
]:
    values = {
        CURRENT_ML_THRESHOLD
    }

    value = 0.30

    while value <= 0.8000001:
        values.add(
            round(
                value,
                3,
            )
        )

        value += 0.025

    return sorted(
        values
    )


def metric_value(
    row: dict[str, Any],
    name: str,
    default: float = -1.0,
) -> float:
    value = (
        row.get(
            name
        )
    )

    if value is None:
        return default

    return float(
        value
    )


def choose_best_f1(
    rows: list[
        dict[str, Any]
    ],
) -> dict[str, Any]:
    return max(
        rows,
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
                1.0,
            ),

            metric_value(
                row,
                "precision",
            ),
        ),
    )


def choose_best_f1_with_min_recall(
    rows: list[
        dict[str, Any]
    ],
    min_recall: float,
) -> dict[str, Any] | None:
    candidates = [
        row
        for row
        in rows

        if (
            row.get(
                "recall"
            )
            is not None

            and float(
                row[
                    "recall"
                ]
            )
            >= min_recall
        )
    ]

    if not candidates:
        return None

    return max(
        candidates,
        key=lambda row: (
            metric_value(
                row,
                "f1",
            ),

            -metric_value(
                row,
                "fpr",
                1.0,
            ),

            metric_value(
                row,
                "precision",
            ),

            metric_value(
                row,
                "recall",
            ),
        ),
    )


def choose_min_fpr_with_min_recall(
    rows: list[
        dict[str, Any]
    ],
    min_recall: float,
) -> dict[str, Any] | None:
    candidates = [
        row
        for row
        in rows

        if (
            row.get(
                "recall"
            )
            is not None

            and float(
                row[
                    "recall"
                ]
            )
            >= min_recall
        )
    ]

    if not candidates:
        return None

    return min(
        candidates,
        key=lambda row: (
            metric_value(
                row,
                "fpr",
                1.0,
            ),

            -metric_value(
                row,
                "f1",
            ),

            -metric_value(
                row,
                "precision",
            ),

            -metric_value(
                row,
                "recall",
            ),
        ),
    )


def choose_max_recall_with_max_fpr(
    rows: list[
        dict[str, Any]
    ],
    max_fpr: float,
) -> dict[str, Any] | None:
    candidates = [
        row
        for row
        in rows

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
                1.0,
            ),
        ),
    )


def describe(
    name: str,
    row: dict[str, Any] | None,
) -> None:
    if row is None:
        print(
            f"\n{name}: "
            "нет кандидата"
        )

        return

    print(
        f"\n{name}"
    )

    print(
        (
            "ML t="
            "{:.6f}"
            " | weights H/ML/TI="
            "{:.2f}/{:.2f}/{:.2f}"
            " | decision t={}"
        ).format(
            row[
                "ml_threshold"
            ],

            row[
                "w_heuristic"
            ],

            row[
                "w_ml"
            ],

            row[
                "w_ti"
            ],

            row[
                "screening_threshold"
            ],
        )
    )

    print(
        "TP="
        f"{row['tp']} "
        "TN="
        f"{row['tn']} "
        "FP="
        f"{row['fp']} "
        "FN="
        f"{row['fn']}"
    )

    print(
        "Recall="
        f"{format_percent(
            row[
                'recall'
            ]
        )}"
        " | Precision="
        f"{format_percent(
            row[
                'precision'
            ]
        )}"
        " | FPR="
        f"{format_percent(
            row[
                'fpr'
            ]
        )}"
        " | F1="
        f"{format_percent(
            row[
                'f1'
            ]
        )}"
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
            extrasaction="ignore",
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
        "T5.2 — URL FUSION "
        "CONFIGURATION SEARCH"
    )

    print(
        "=" * 72
    )

    print(
        "\nНастраиваем ТОЛЬКО "
        "на validation set."
    )

    print(
        "Рабочий код пока "
        "НЕ меняется."
    )

    print(
        "Final test "
        "НЕ используется.\n"
    )

    samples = (
        build_samples()
    )

    print(
        f"Samples: "
        f"{len(samples)}"
    )

    # --------------------------------------------------
    # 1. Проверяем, что offline-формула
    # точно воспроизводит текущий analyzer.
    # --------------------------------------------------

    current_scores = [
        calculate_candidate_score(
            sample,
            ml_threshold=(
                CURRENT_ML_THRESHOLD
            ),
            w_h=(
                CURRENT_WEIGHTS[
                    0
                ]
            ),
            w_ml=(
                CURRENT_WEIGHTS[
                    1
                ]
            ),
            w_ti=(
                CURRENT_WEIGHTS[
                    2
                ]
            ),
        )

        for sample
        in samples
    ]

    mismatches = [
        (
            sample.sample_id,
            sample.baseline_score,
            score,
        )

        for (
            sample,
            score,
        )
        in zip(
            samples,
            current_scores,
            strict=True,
        )

        if (
            sample.baseline_score
            != score
        )
    ]

    if mismatches:
        preview = ", ".join(
            (
                f"{sample_id}: "
                f"baseline={baseline}, "
                f"offline={offline}"
            )

            for (
                sample_id,
                baseline,
                offline,
            )
            in mismatches[
                :10
            ]
        )

        raise RuntimeError(
            "Offline-формула "
            "не воспроизвела "
            "текущий Analyzer. "
            "Несовпадений: "
            f"{len(mismatches)}. "
            "Примеры: "
            f"{preview}"
        )

    print(
        "Current formula reproduction: "
        "400/400 exact"
    )

    baseline_metrics = (
        metrics_from_scores(
            samples,
            current_scores,
            CURRENT_SCREENING_THRESHOLD,
        )
    )

    baseline = {
        "ml_threshold":
            CURRENT_ML_THRESHOLD,

        "w_heuristic":
            CURRENT_WEIGHTS[
                0
            ],

        "w_ml":
            CURRENT_WEIGHTS[
                1
            ],

        "w_ti":
            CURRENT_WEIGHTS[
                2
            ],

        "screening_threshold":
            CURRENT_SCREENING_THRESHOLD,

        **baseline_metrics,
    }

    # --------------------------------------------------
    # 2. Контролируемое пространство поиска.
    # --------------------------------------------------

    weight_configs = (
        build_weight_configs()
    )

    ml_thresholds = (
        build_ml_thresholds()
    )

    decision_thresholds = list(
        range(
            15,
            61,
        )
    )

    print(
        "Weight configs: "
        f"{len(weight_configs)}"
    )

    print(
        "ML thresholds: "
        f"{len(ml_thresholds)}"
    )

    print(
        "Decision thresholds: "
        f"{len(decision_thresholds)}"
    )

    rows: list[
        dict[str, Any]
    ] = []

    for ml_threshold in (
        ml_thresholds
    ):
        for (
            w_h,
            w_ml,
            w_ti,
        ) in weight_configs:
            scores = [
                calculate_candidate_score(
                    sample,
                    ml_threshold=(
                        ml_threshold
                    ),
                    w_h=w_h,
                    w_ml=w_ml,
                    w_ti=w_ti,
                )

                for sample
                in samples
            ]

            for (
                decision_threshold
            ) in decision_thresholds:
                metrics = (
                    metrics_from_scores(
                        samples,
                        scores,
                        decision_threshold,
                    )
                )

                rows.append(
                    {
                        "ml_threshold":
                            ml_threshold,

                        "w_heuristic":
                            w_h,

                        "w_ml":
                            w_ml,

                        "w_ti":
                            w_ti,

                        "screening_threshold":
                            decision_threshold,

                        **metrics,
                    }
                )

    # --------------------------------------------------
    # 3. Разные критерии отбора.
    # --------------------------------------------------

    best_f1 = (
        choose_best_f1(
            rows
        )
    )

    best_no_recall_loss = (
        choose_best_f1_with_min_recall(
            rows,
            baseline_metrics[
                "recall"
            ],
        )
    )

    min_fpr_no_recall_loss = (
        choose_min_fpr_with_min_recall(
            rows,
            baseline_metrics[
                "recall"
            ],
        )
    )

    best_recall_fpr20 = (
        choose_max_recall_with_max_fpr(
            rows,
            0.20,
        )
    )

    best_recall_fpr30 = (
        choose_max_recall_with_max_fpr(
            rows,
            0.30,
        )
    )

    best_f1_recall90 = (
        choose_best_f1_with_min_recall(
            rows,
            0.90,
        )
    )

    dominating = [
        row
        for row
        in rows

        if (
            row[
                "recall"
            ]
            is not None

            and row[
                "fpr"
            ]
            is not None

            and float(
                row[
                    "recall"
                ]
            )
            >= float(
                baseline_metrics[
                    "recall"
                ]
            )

            and float(
                row[
                    "fpr"
                ]
            )
            <= float(
                baseline_metrics[
                    "fpr"
                ]
            )

            and (
                float(
                    row[
                        "recall"
                    ]
                )
                > float(
                    baseline_metrics[
                        "recall"
                    ]
                )

                or float(
                    row[
                        "fpr"
                    ]
                )
                < float(
                    baseline_metrics[
                        "fpr"
                    ]
                )
            )
        )
    ]

    top_dominating = sorted(
        dominating,
        key=lambda row: (
            -metric_value(
                row,
                "f1",
            ),

            metric_value(
                row,
                "fpr",
                1.0,
            ),

            -metric_value(
                row,
                "recall",
            ),
        ),
    )[
        :25
    ]

    output_csv = (
        RESULTS_DIR
        / "url_fusion_grid_results.csv"
    )

    output_json = (
        RESULTS_DIR
        / "url_fusion_validation_summary.json"
    )

    top_csv = (
        RESULTS_DIR
        / "url_fusion_top_candidates.csv"
    )

    write_csv(
        output_csv,
        rows,
    )

    write_csv(
        top_csv,
        top_dominating,
    )

    report = {
        "experiment_stage":
            "T5.2",

        "created_at_utc":
            datetime.now(
                timezone.utc
            ).isoformat(),

        "samples":
            len(
                samples
            ),

        "current_formula_reproduced_exactly":
            True,

        "search_space": {
            "ml_thresholds":
                ml_thresholds,

            "weights":
                [
                    list(
                        item
                    )

                    for item
                    in weight_configs
                ],

            "screening_thresholds":
                decision_thresholds,

            "total_configurations":
                len(
                    rows
                ),
        },

        "baseline":
            baseline,

        "best_f1_overall":
            best_f1,

        "best_f1_without_recall_loss":
            best_no_recall_loss,

        "min_fpr_without_recall_loss":
            min_fpr_no_recall_loss,

        "best_f1_with_recall_at_least_90pct":
            best_f1_recall90,

        "best_recall_with_fpr_le_20pct":
            best_recall_fpr20,

        "best_recall_with_fpr_le_30pct":
            best_recall_fpr30,

        "configurations_dominating_baseline":
            len(
                dominating
            ),

        "selection_rule":
            (
                "Основной кандидат: "
                "максимальный F1 среди "
                "конфигураций, у которых "
                "Recall не ниже текущего "
                "baseline. Final test "
                "для настройки не используется."
            ),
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
        "RESULTS"
    )

    print(
        "=" * 72
    )

    describe(
        "CURRENT BASELINE",
        baseline,
    )

    describe(
        (
            "PRIMARY: BEST F1 "
            "WITHOUT RECALL LOSS"
        ),
        best_no_recall_loss,
    )

    describe(
        (
            "MIN FPR "
            "WITHOUT RECALL LOSS"
        ),
        min_fpr_no_recall_loss,
    )

    describe(
        (
            "BEST F1 "
            "WITH RECALL >= 90%"
        ),
        best_f1_recall90,
    )

    describe(
        (
            "BEST RECALL "
            "WITH FPR <= 20%"
        ),
        best_recall_fpr20,
    )

    describe(
        (
            "BEST RECALL "
            "WITH FPR <= 30%"
        ),
        best_recall_fpr30,
    )

    describe(
        "BEST F1 OVERALL",
        best_f1,
    )

    print(
        "\nConfigurations "
        "dominating baseline: "
        f"{len(dominating)}"
    )

    print(
        "\nAll configs: "
        f"{output_csv}"
    )

    print(
        "Top dominating: "
        f"{top_csv}"
    )

    print(
        "Summary: "
        f"{output_json}"
    )

    print(
        "\nВАЖНО: если PRIMARY "
        "реально улучшает baseline, "
        "следующим шагом мы "
        "зафиксируем его как "
        "validation-selected candidate."
    )

    print(
        "После этого уже внесём "
        "эти параметры в реальный "
        "Analyzer, перепроверим "
        "validation и только затем "
        "один раз откроем final test."
    )


if __name__ == "__main__":
    main()