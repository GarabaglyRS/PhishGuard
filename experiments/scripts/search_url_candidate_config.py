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
    calculate_trust_signal,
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


EXPERIMENT_ROOT = (
    PROJECT_ROOT
    / "experiments"
)

RESULTS_DIR = (
    EXPERIMENT_ROOT
    / "results"
)

VALIDATION_PATH = (
    EXPERIMENT_ROOT
    / "data"
    / "prepared"
    / "url_validation.csv"
)

PREDICTIONS_PATH = (
    RESULTS_DIR
    / "url_candidate_validation_predictions.csv"
)

CANDIDATE_REPORT_PATH = (
    RESULTS_DIR
    / "url_candidate_model_validation.json"
)


GRID_PATH = (
    RESULTS_DIR
    / "url_candidate_config_grid.csv"
)

TOP_PATH = (
    RESULTS_DIR
    / "url_candidate_config_top.csv"
)

REPORT_PATH = (
    RESULTS_DIR
    / "url_candidate_config_search.json"
)


CURRENT_WEIGHTS = (
    0.25,
    0.55,
    0.20,
)

CURRENT_SCREENING_THRESHOLD = 25


GRID_FIELDS = [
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

    probability: float

    heuristic_score: int

    ti_score: int | None

    ti_matched: bool

    normalized_url: Any

    has_high_severity_evidence: bool

    stored_candidate_score: int

    stored_baseline_score: int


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


def clamp(
    value: float,
) -> int:

    return max(
        0,
        min(
            round(
                value
            ),
            100,
        ),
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


def load_candidate_threshold(
) -> float:

    if not (
        CANDIDATE_REPORT_PATH
        .exists()
    ):

        raise FileNotFoundError(
            "Не найден отчёт candidate: "
            f"{CANDIDATE_REPORT_PATH}"
        )


    report = json.loads(
        CANDIDATE_REPORT_PATH
        .read_text(
            encoding="utf-8"
        )
    )


    return float(
        report[
            "candidate_threshold"
        ]
    )


def calculate_ml_risk(
    probability: float,
    threshold: float,
) -> float:

    probability = max(
        0.0,
        min(
            probability,
            1.0,
        ),
    )


    threshold = max(
        0.01,
        min(
            threshold,
            0.99,
        ),
    )


    if (
        probability
        <= threshold
    ):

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


def candidate_score(
    sample: Sample,
    *,
    ml_threshold: float,
    w_h: float,
    w_ml: float,
    w_ti: float,
) -> int:

    h = clamp(
        sample.heuristic_score
    )


    ml_risk = (
        calculate_ml_risk(
            sample.probability,
            ml_threshold,
        )
    )


    weighted_sum = (
        h * w_h
        + ml_risk * w_ml
    )


    available_weight = (
        w_h
        + w_ml
    )


    minimum_score = h


    if (
        sample.ti_score
        is not None
    ):

        ti = clamp(
            sample.ti_score
        )


        weighted_sum += (
            ti * w_ti
        )


        available_weight += (
            w_ti
        )


        minimum_score = max(
            minimum_score,
            ti,
        )


    weighted_score = (
        weighted_sum
        / available_weight
    )


    score_before_trust = (
        clamp(
            max(
                minimum_score,
                weighted_score,
            )
        )
    )


    if sample.ti_matched:

        trust_adjustment = 0

    else:

        trust_signal = (
            calculate_trust_signal(
                score_before_trust=(
                    score_before_trust
                ),

                has_high_severity_evidence=(
                    sample
                    .has_high_severity_evidence
                ),

                normalized_url=(
                    sample
                    .normalized_url
                ),
            )
        )


        trust_adjustment = (
            0

            if trust_signal
            is None

            else int(
                trust_signal
                .applied_adjustment
            )
        )


    return max(
        0,
        min(
            (
                score_before_trust
                + trust_adjustment
            ),
            100,
        ),
    )


def build_samples(
) -> list[
    Sample
]:

    validation_rows = (
        load_csv(
            VALIDATION_PATH
        )
    )


    prediction_rows = (
        load_csv(
            PREDICTIONS_PATH
        )
    )


    predictions = {
        row[
            "sample_id"
        ]:
            row

        for row
        in prediction_rows
    }


    samples: list[
        Sample
    ] = []


    for row in validation_rows:

        sample_id = (
            row[
                "sample_id"
            ]
        )


        stored = (
            predictions.get(
                sample_id
            )
        )


        if stored is None:

            raise RuntimeError(
                "Нет candidate prediction "
                f"для {sample_id}"
            )


        raw_url = (
            row[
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


        ti_raw = str(
            stored.get(
                "ti_risk_score",
                "",
            )
        ).strip()


        ti_score = (
            int(
                round(
                    float(
                        ti_raw
                    )
                )
            )

            if ti_raw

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

                probability=float(
                    stored[
                        "candidate_ml_probability"
                    ]
                ),

                heuristic_score=int(
                    round(
                        float(
                            stored[
                                "heuristic_score"
                            ]
                        )
                    )
                ),

                ti_score=(
                    ti_score
                ),

                ti_matched=(
                    parse_bool(
                        stored[
                            "ti_matched"
                        ]
                    )
                ),

                normalized_url=(
                    normalized
                ),

                has_high_severity_evidence=(
                    has_high
                ),

                stored_candidate_score=int(
                    round(
                        float(
                            stored[
                                "candidate_final_score"
                            ]
                        )
                    )
                ),

                stored_baseline_score=int(
                    round(
                        float(
                            stored[
                                "baseline_final_score"
                            ]
                        )
                    )
                ),
            )
        )


    return samples


def metrics_from_scores(
    samples: list[
        Sample
    ],

    scores: list[int],

    threshold: int,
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

        prediction = int(
            score
            >= threshold
        )


        if (
            sample.label == 1
            and prediction == 1
        ):

            tp += 1


        elif (
            sample.label == 0
            and prediction == 0
        ):

            tn += 1


        elif (
            sample.label == 0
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


    accuracy = safe_divide(
        tp + tn,
        tp + tn + fp + fn,
    )


    if (
        recall is None

        or precision is None

        or (
            recall
            + precision
        )
        == 0
    ):

        f1 = None

    else:

        f1 = (
            2
            * recall
            * precision
            / (
                recall
                + precision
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


def build_weights(
) -> list[
    tuple[
        float,
        float,
        float,
    ]
]:

    values: set[
        tuple[
            float,
            float,
            float,
        ]
    ] = {
        CURRENT_WEIGHTS
    }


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


            values.add(
                (
                    h_i / 10,
                    ml_i / 10,
                    ti_i / 10,
                )
            )


    return sorted(
        values
    )


def build_ml_thresholds(
    exact_candidate: float,
) -> list[float]:

    values = {
        float(
            exact_candidate
        )
    }


    current = 0.25


    while current <= 0.8000001:

        values.add(
            round(
                current,
                3,
            )
        )

        current += 0.025


    return sorted(
        values
    )


def metric(
    row: dict[str, Any],
    key: str,
    default: float = -1,
) -> float:

    value = row.get(
        key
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
    *,
    minimum_recall: float | None = None,
) -> dict[str, Any] | None:

    candidates = rows


    if (
        minimum_recall
        is not None
    ):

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
                >= minimum_recall
            )
        ]


    if not candidates:

        return None


    return max(
        candidates,

        key=lambda row: (
            metric(
                row,
                "f1",
            ),

            -metric(
                row,
                "fpr",
                1,
            ),

            metric(
                row,
                "precision",
            ),

            metric(
                row,
                "recall",
            ),
        ),
    )


def choose_min_fpr(
    rows: list[
        dict[str, Any]
    ],
    *,
    minimum_recall: float,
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
            >= minimum_recall
        )
    ]


    if not candidates:

        return None


    return min(
        candidates,

        key=lambda row: (
            metric(
                row,
                "fpr",
                1,
            ),

            -metric(
                row,
                "f1",
            ),

            -metric(
                row,
                "precision",
            ),
        ),
    )


def choose_max_recall(
    rows: list[
        dict[str, Any]
    ],
    *,
    maximum_fpr: float,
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
            <= maximum_fpr
        )
    ]


    if not candidates:

        return None


    return max(
        candidates,

        key=lambda row: (
            metric(
                row,
                "recall",
            ),

            metric(
                row,
                "f1",
            ),

            metric(
                row,
                "precision",
            ),
        ),
    )


def describe(
    name: str,
    row: dict[str, Any] | None,
) -> None:

    print(
        "\n"
        + name
    )


    if row is None:

        print(
            "Нет подходящего "
            "кандидата."
        )

        return


    print(
        (
            "ML t={:.6f} | "
            "H/ML/TI="
            "{:.2f}/{:.2f}/{:.2f} | "
            "decision t={}"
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
        "TP={tp} TN={tn} "
        "FP={fp} FN={fn}".format(
            **row
        )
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
                GRID_FIELDS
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
        "T5.5 — CANDIDATE URL "
        "CONFIGURATION SEARCH"
    )

    print(
        "=" * 72
    )


    print(
        "\nCandidate model "
        "НЕ переобучается."
    )

    print(
        "Рабочий Analyzer "
        "НЕ изменяется."
    )

    print(
        "Final test "
        "НЕ используется.\n"
    )


    samples = (
        build_samples()
    )


    candidate_threshold = (
        load_candidate_threshold()
    )


    print(
        f"Samples: {len(samples)}"
    )

    print(
        "Candidate model threshold: "
        f"{candidate_threshold:.6f}"
    )


    # --------------------------------------------------
    # Проверяем точное воспроизведение
    # уже полученного candidate result.
    # --------------------------------------------------

    reproduced_scores = [
        candidate_score(
            sample,

            ml_threshold=(
                candidate_threshold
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
            sample.stored_candidate_score,
            score,
        )

        for (
            sample,
            score,
        )
        in zip(
            samples,
            reproduced_scores,
            strict=True,
        )

        if (
            sample
            .stored_candidate_score
            != score
        )
    ]


    if mismatches:

        preview = ", ".join(
            (
                f"{sample_id}: "
                f"stored={stored}, "
                f"offline={offline}"
            )

            for (
                sample_id,
                stored,
                offline,
            )
            in mismatches[:10]
        )


        raise RuntimeError(
            "Не удалось точно "
            "воспроизвести candidate "
            "system score. "
            f"Mismatches="
            f"{len(mismatches)}. "
            f"{preview}"
        )


    print(
        "Candidate formula reproduction: "
        "400/400 exact"
    )


    baseline_scores = [
        sample.stored_baseline_score

        for sample
        in samples
    ]


    baseline_metrics = (
        metrics_from_scores(
            samples,
            baseline_scores,
            CURRENT_SCREENING_THRESHOLD,
        )
    )


    candidate_current_metrics = (
        metrics_from_scores(
            samples,
            reproduced_scores,
            CURRENT_SCREENING_THRESHOLD,
        )
    )


    baseline = {
        "ml_threshold":
            0.556632,

        "w_heuristic":
            0.25,

        "w_ml":
            0.55,

        "w_ti":
            0.20,

        "screening_threshold":
            25,

        **baseline_metrics,
    }


    candidate_current = {
        "ml_threshold":
            candidate_threshold,

        "w_heuristic":
            0.25,

        "w_ml":
            0.55,

        "w_ti":
            0.20,

        "screening_threshold":
            25,

        **candidate_current_metrics,
    }


    weights = (
        build_weights()
    )


    ml_thresholds = (
        build_ml_thresholds(
            candidate_threshold
        )
    )


    screening_thresholds = list(
        range(
            10,
            61,
        )
    )


    print(
        "Weight configs: "
        f"{len(weights)}"
    )

    print(
        "ML thresholds: "
        f"{len(ml_thresholds)}"
    )

    print(
        "Screening thresholds: "
        f"{len(screening_thresholds)}"
    )


    grid: list[
        dict[str, Any]
    ] = []


    for ml_threshold in (
        ml_thresholds
    ):

        for (
            w_h,
            w_ml,
            w_ti,
        ) in weights:

            scores = [
                candidate_score(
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
                screening_threshold
            ) in screening_thresholds:

                metrics = (
                    metrics_from_scores(
                        samples,

                        scores,

                        screening_threshold,
                    )
                )


                grid.append(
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
                            screening_threshold,

                        **metrics,
                    }
                )


    minimum_recall = float(
        baseline_metrics[
            "recall"
        ]
    )


    best_no_recall_loss = (
        choose_best_f1(
            grid,

            minimum_recall=(
                minimum_recall
            ),
        )
    )


    min_fpr_no_recall_loss = (
        choose_min_fpr(
            grid,

            minimum_recall=(
                minimum_recall
            ),
        )
    )


    best_recall_fpr20 = (
        choose_max_recall(
            grid,

            maximum_fpr=0.20,
        )
    )


    best_recall_fpr30 = (
        choose_max_recall(
            grid,

            maximum_fpr=0.30,
        )
    )


    best_recall_fpr40 = (
        choose_max_recall(
            grid,

            maximum_fpr=0.40,
        )
    )


    best_overall_f1 = (
        choose_best_f1(
            grid
        )
    )


    dominant = [
        row

        for row
        in grid

        if (
            row.get(
                "recall"
            )
            is not None

            and row.get(
                "fpr"
            )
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
            < float(
                baseline_metrics[
                    "fpr"
                ]
            )

            and (
                row.get(
                    "f1"
                )
                is not None

                and float(
                    row[
                        "f1"
                    ]
                )
                > float(
                    baseline_metrics[
                        "f1"
                    ]
                )
            )
        )
    ]


    top = sorted(
        dominant,

        key=lambda row: (
            -metric(
                row,
                "f1",
            ),

            metric(
                row,
                "fpr",
                1,
            ),

            -metric(
                row,
                "recall",
            ),
        ),
    )[:50]


    write_csv(
        GRID_PATH,
        grid,
    )


    write_csv(
        TOP_PATH,
        top,
    )


    report = {
        "experiment_stage":
            "T5.5",

        "created_at_utc":
            datetime.now(
                timezone.utc
            ).isoformat(),

        "samples":
            len(
                samples
            ),

        "final_test_used":
            False,

        "candidate_reproduced_exactly":
            True,

        "baseline":
            baseline,

        "candidate_original_config":
            candidate_current,

        "best_f1_without_recall_loss":
            best_no_recall_loss,

        "minimum_fpr_without_recall_loss":
            min_fpr_no_recall_loss,

        "best_recall_with_fpr_le_20pct":
            best_recall_fpr20,

        "best_recall_with_fpr_le_30pct":
            best_recall_fpr30,

        "best_recall_with_fpr_le_40pct":
            best_recall_fpr40,

        "best_f1_overall":
            best_overall_f1,

        "dominant_configurations":
            len(
                dominant
            ),

        "selection_rule":
            (
                "Primary candidate is the "
                "highest-F1 configuration "
                "whose Recall is not below "
                "the current production "
                "baseline of 83%, while "
                "also seeking lower FPR."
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
        "CURRENT PRODUCTION BASELINE",
        baseline,
    )


    describe(
        "CANDIDATE — ORIGINAL CONFIG",
        candidate_current,
    )


    describe(
        (
            "PRIMARY — BEST F1 "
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
        (
            "BEST RECALL "
            "WITH FPR <= 40%"
        ),
        best_recall_fpr40,
    )


    describe(
        "BEST F1 OVERALL",
        best_overall_f1,
    )


    print(
        "\nDominant configurations "
        "vs production baseline: "
        f"{len(dominant)}"
    )


    print(
        f"\nGrid:    {GRID_PATH}"
    )

    print(
        f"Top:     {TOP_PATH}"
    )

    print(
        f"Report:  {REPORT_PATH}"
    )


    print(
        "\nРабочая модель "
        "по-прежнему НЕ изменена."
    )

    print(
        "Final test "
        "по-прежнему закрыт."
    )


if __name__ == "__main__":
    main()