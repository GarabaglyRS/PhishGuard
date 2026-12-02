from __future__ import annotations

import csv
import hashlib
import json
import math
import statistics
import sys
import time

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd


PROJECT_ROOT = Path(
    __file__
).resolve().parents[2]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(
        0,
        str(PROJECT_ROOT),
    )


from app.analyzers.url.analyzer import (  # noqa: E402
    analyze_url,
    calculate_trust_signal,
    remove_duplicate_identity_signals,
)

from app.analyzers.url.domain_impersonation import (  # noqa: E402
    evaluate_domain_impersonation,
)

from app.analyzers.url.heuristics import (  # noqa: E402
    evaluate_url_heuristics,
)

from app.analyzers.url.ml_features import (  # noqa: E402
    FEATURE_NAMES_NO_HTTPS,
    extract_ml_features,
)

from app.analyzers.url.normalizer import (  # noqa: E402
    normalize_url,
)


EXPERIMENT_ROOT = (
    PROJECT_ROOT
    / "experiments"
)

FINAL_TEST_PATH = (
    EXPERIMENT_ROOT
    / "data"
    / "prepared"
    / "url_final_test.csv"
)

CANDIDATE_MODEL_PATH = (
    EXPERIMENT_ROOT
    / "models"
    / "url"
    / "phishing_url_model_candidate.joblib"
)

RESULTS_DIR = (
    EXPERIMENT_ROOT
    / "results"
)

FREEZE_PATH = (
    RESULTS_DIR
    / "url_final_frozen_configuration.json"
)

PREDICTIONS_PATH = (
    RESULTS_DIR
    / "url_final_test_predictions.csv"
)

METRICS_PATH = (
    RESULTS_DIR
    / "url_final_test_metrics.json"
)

SUMMARY_PATH = (
    RESULTS_DIR
    / "url_final_test_summary.md"
)


# ============================================================
# КОНФИГУРАЦИЯ ЗАМОРОЖЕНА ПО РЕЗУЛЬТАТАМ VALIDATION.
# ПОСЛЕ FINAL TEST НЕ МЕНЯТЬ.
# ============================================================

CANDIDATE_ML_THRESHOLD = 0.40

CANDIDATE_W_HEURISTIC = 0.10

CANDIDATE_W_ML = 0.30

CANDIDATE_W_TI = 0.60

SYSTEM_SCREENING_THRESHOLD = 25


REFERENCE = {
    "recall": 0.961,
    "fnr": 0.039,
    "precision": 0.965,
    "fdr": 0.035,
    "f1": 0.963,
}


OUTPUT_FIELDS = [
    "sample_id",
    "true_label",
    "label",
    "source",
    "registered_domain",
    "url_sha256",

    "heuristic_score",

    "candidate_ml_probability",
    "candidate_ml_threshold",
    "candidate_ml_risk",

    "ti_status",
    "ti_matched",
    "ti_risk_score",
    "ti_providers",

    "candidate_score_before_trust",
    "candidate_trust_adjustment",
    "candidate_final_score",
    "candidate_prediction",
    "candidate_case",

    "baseline_final_score",
    "baseline_prediction",
    "baseline_case",

    "elapsed_ms",

    "status",
    "error_type",
    "error_message",
]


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


def clamp_score(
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


def load_final_rows(
) -> list[
    dict[str, str]
]:

    if not FINAL_TEST_PATH.exists():

        raise FileNotFoundError(
            "Не найден final test: "
            f"{FINAL_TEST_PATH}"
        )


    with FINAL_TEST_PATH.open(
        "r",
        encoding="utf-8-sig",
        newline="",
    ) as file:

        rows = list(
            csv.DictReader(
                file
            )
        )


    if len(rows) != 600:

        raise RuntimeError(
            "Ожидалось ровно "
            "600 final-test объектов, "
            f"получено {len(rows)}."
        )


    phishing = sum(
        1
        for row
        in rows

        if (
            row[
                "true_label"
            ]
            == "phishing"
        )
    )


    legitimate = sum(
        1
        for row
        in rows

        if (
            row[
                "true_label"
            ]
            == "legitimate"
        )
    )


    if (
        phishing != 300
        or legitimate != 300
    ):

        raise RuntimeError(
            "Нарушен баланс final test: "
            f"phishing={phishing}, "
            f"legitimate={legitimate}"
        )


    wrong_split = [
        row[
            "sample_id"
        ]

        for row
        in rows

        if (
            row.get(
                "split"
            )
            != "final_test"
        )
    ]


    if wrong_split:

        raise RuntimeError(
            "В файле обнаружен "
            "не-final_test объект: "
            f"{wrong_split[0]}"
        )


    return rows


def build_feature_frame(
    rows: list[
        dict[str, str]
    ],
) -> pd.DataFrame:

    matrix = np.empty(
        (
            len(
                rows
            ),
            len(
                FEATURE_NAMES_NO_HTTPS
            ),
        ),
        dtype=np.float32,
    )


    for (
        index,
        row,
    ) in enumerate(
        rows
    ):

        normalized = normalize_url(
            row[
                "url"
            ]
        )


        features = (
            extract_ml_features(
                normalized
            )
        )


        matrix[
            index
        ] = [
            features[
                name
            ]

            for name
            in FEATURE_NAMES_NO_HTTPS
        ]


    return pd.DataFrame(
        matrix,

        columns=(
            FEATURE_NAMES_NO_HTTPS
        ),
    )


def classify_case(
    label: int,
    prediction: int,
) -> str:

    if (
        label == 1
        and prediction == 1
    ):

        return "TP"


    if (
        label == 0
        and prediction == 0
    ):

        return "TN"


    if (
        label == 0
        and prediction == 1
    ):

        return "FP"


    return "FN"


def calculate_candidate_score(
    *,
    heuristic_score: int,
    ml_probability: float,
    ti_score: int | None,
    ti_matched: bool,
    normalized_url,
) -> tuple[
    int,
    int,
    float,
]:

    ml_risk = calculate_ml_risk(
        ml_probability,
        CANDIDATE_ML_THRESHOLD,
    )


    weighted_sum = (
        heuristic_score
        * CANDIDATE_W_HEURISTIC

        + ml_risk
        * CANDIDATE_W_ML
    )


    available_weight = (
        CANDIDATE_W_HEURISTIC
        + CANDIDATE_W_ML
    )


    minimum_score = (
        heuristic_score
    )


    if ti_score is not None:

        weighted_sum += (
            ti_score
            * CANDIDATE_W_TI
        )


        available_weight += (
            CANDIDATE_W_TI
        )


        minimum_score = max(
            minimum_score,
            ti_score,
        )


    weighted_score = (
        weighted_sum
        / available_weight
    )


    score_before_trust = (
        clamp_score(
            max(
                minimum_score,
                weighted_score,
            )
        )
    )


    structural = (
        evaluate_url_heuristics(
            normalized_url
        )
    )


    impersonation = (
        evaluate_domain_impersonation(
            normalized_url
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


    if ti_matched:

        trust_adjustment = 0

    else:

        trust_signal = (
            calculate_trust_signal(
                score_before_trust=(
                    score_before_trust
                ),

                has_high_severity_evidence=(
                    has_high
                ),

                normalized_url=(
                    normalized_url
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


    final_score = max(
        0,
        min(
            score_before_trust
            + trust_adjustment,
            100,
        ),
    )


    return (
        final_score,
        trust_adjustment,
        ml_risk,
    )


def calculate_metrics(
    rows: list[
        dict[str, Any]
    ],
    *,
    prefix: str,
) -> dict[str, Any]:

    tp = 0
    tn = 0
    fp = 0
    fn = 0


    prediction_field = (
        f"{prefix}_prediction"
    )


    for row in rows:

        label = int(
            row[
                "label"
            ]
        )


        prediction = int(
            row[
                prediction_field
            ]
        )


        if (
            label == 1
            and prediction == 1
        ):

            tp += 1


        elif (
            label == 0
            and prediction == 0
        ):

            tn += 1


        elif (
            label == 0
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

        "specificity":
            specificity,

        "accuracy":
            accuracy,

        "f1":
            f1,
    }


def percentile_nearest_rank(
    values: list[float],
    fraction: float,
) -> float | None:

    if not values:

        return None


    ordered = sorted(
        values
    )


    rank = max(
        1,
        math.ceil(
            fraction
            * len(
                ordered
            )
        ),
    )


    return ordered[
        rank - 1
    ]


def timing_summary(
    rows: list[
        dict[str, Any]
    ],
) -> dict[str, Any]:

    values = [
        float(
            row[
                "elapsed_ms"
            ]
        )

        for row
        in rows

        if (
            row.get(
                "status"
            )
            == "completed"
        )
    ]


    if not values:

        return {
            "count":
                0,

            "mean_ms":
                None,

            "median_ms":
                None,

            "min_ms":
                None,

            "max_ms":
                None,

            "p95_ms":
                None,
        }


    return {
        "count":
            len(
                values
            ),

        "mean_ms":
            statistics.fmean(
                values
            ),

        "median_ms":
            statistics.median(
                values
            ),

        "min_ms":
            min(
                values
            ),

        "max_ms":
            max(
                values
            ),

        "p95_ms":
            percentile_nearest_rank(
                values,
                0.95,
            ),
    }


def reference_comparison(
    metrics: dict[str, Any],
) -> dict[str, Any]:

    result = {}


    for metric in (
        "recall",
        "fnr",
        "precision",
        "fdr",
        "f1",
    ):

        actual = metrics[
            metric
        ]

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
                    actual
                    - reference
                )
                * 100,
        }


    return result


def write_csv(
    rows: list[
        dict[str, Any]
    ],
) -> None:

    with PREDICTIONS_PATH.open(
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


def write_markdown(
    *,
    baseline: dict[str, Any],
    candidate: dict[str, Any],
    delta: dict[str, float],
    comparison: dict[str, Any],
    timing: dict[str, Any],
) -> None:

    lines = [
        "# T6 — Final test URL Analyzer",
        "",
        "Конфигурация была зафиксирована "
        "до открытия final test.",
        "",
        "## Зафиксированная конфигурация",
        "",
        "| Параметр | Значение |",
        "|---|---:|",
        f"| ML threshold | "
        f"{CANDIDATE_ML_THRESHOLD:.2f} |",
        f"| H weight | "
        f"{CANDIDATE_W_HEURISTIC:.2f} |",
        f"| ML weight | "
        f"{CANDIDATE_W_ML:.2f} |",
        f"| TI weight | "
        f"{CANDIDATE_W_TI:.2f} |",
        f"| Screening threshold | "
        f"{SYSTEM_SCREENING_THRESHOLD} |",
        "",
        "## Итоговое качество",
        "",
        "| Метрика | Baseline | "
        "Frozen candidate | "
        "External reference |",
        "|---|---:|---:|---:|",
        (
            "| Recall | "
            f"{format_percent(baseline['recall'])} | "
            f"{format_percent(candidate['recall'])} | "
            f"{format_percent(REFERENCE['recall'])} |"
        ),
        (
            "| FNR | "
            f"{format_percent(baseline['fnr'])} | "
            f"{format_percent(candidate['fnr'])} | "
            f"{format_percent(REFERENCE['fnr'])} |"
        ),
        (
            "| Precision | "
            f"{format_percent(baseline['precision'])} | "
            f"{format_percent(candidate['precision'])} | "
            f"{format_percent(REFERENCE['precision'])} |"
        ),
        (
            "| FDR | "
            f"{format_percent(baseline['fdr'])} | "
            f"{format_percent(candidate['fdr'])} | "
            f"{format_percent(REFERENCE['fdr'])} |"
        ),
        (
            "| FPR | "
            f"{format_percent(baseline['fpr'])} | "
            f"{format_percent(candidate['fpr'])} | "
            "— |"
        ),
        (
            "| F1 | "
            f"{format_percent(baseline['f1'])} | "
            f"{format_percent(candidate['f1'])} | "
            f"{format_percent(REFERENCE['f1'])} |"
        ),
        "",
        "## Confusion matrix",
        "",
        "| Вариант | TP | TN | FP | FN |",
        "|---|---:|---:|---:|---:|",
        (
            "| Baseline | "
            f"{baseline['tp']} | "
            f"{baseline['tn']} | "
            f"{baseline['fp']} | "
            f"{baseline['fn']} |"
        ),
        (
            "| Frozen candidate | "
            f"{candidate['tp']} | "
            f"{candidate['tn']} | "
            f"{candidate['fp']} | "
            f"{candidate['fn']} |"
        ),
        "",
        "## Изменение относительно baseline",
        "",
        (
            f"- Recall: "
            f"{delta['recall']:+.2f} п.п."
        ),
        (
            f"- Precision: "
            f"{delta['precision']:+.2f} п.п."
        ),
        (
            f"- FPR: "
            f"{delta['fpr']:+.2f} п.п."
        ),
        (
            f"- F1: "
            f"{delta['f1']:+.2f} п.п."
        ),
        "",
        "## Время URL-анализа",
        "",
        "| Показатель | Значение |",
        "|---|---:|",
        (
            "| Mean | "
            f"{format_number(timing['mean_ms'])} ms |"
        ),
        (
            "| Median | "
            f"{format_number(timing['median_ms'])} ms |"
        ),
        (
            "| P95 | "
            f"{format_number(timing['p95_ms'])} ms |"
        ),
        (
            "| Max | "
            f"{format_number(timing['max_ms'])} ms |"
        ),
        "",
        "> Внешние reference-значения "
        "получены другой моделью "
        "на другой выборке. "
        "Они используются как ориентир, "
        "а не как строго сопоставимый "
        "организационный baseline.",
        "",
        "> Validation и final test "
        "сбалансированы по классам. "
        "Поэтому Precision характеризует "
        "данный экспериментальный набор "
        "и не является оценкой "
        "операционной распространённости "
        "фишинга в реальной организации.",
    ]


    SUMMARY_PATH.write_text(
        "\n".join(
            lines
        ),
        encoding="utf-8",
    )


def main() -> None:

    RESULTS_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )


    if METRICS_PATH.exists():

        raise RuntimeError(
            "FINAL TEST УЖЕ БЫЛ ВЫПОЛНЕН.\n"
            f"Файл существует: "
            f"{METRICS_PATH}\n"
            "Повторный запуск "
            "запрещён методикой."
        )


    print(
        "=" * 72
    )

    print(
        "T6 — FINAL URL TEST"
    )

    print(
        "=" * 72
    )


    print(
        "\nВНИМАНИЕ:"
    )

    print(
        "- конфигурация уже "
        "зафиксирована;"
    )

    print(
        "- параметры после этого "
        "теста НЕ перенастраиваются;"
    )

    print(
        "- используются все "
        "600 final-test URL.\n"
    )


    final_rows = (
        load_final_rows()
    )


    if not (
        CANDIDATE_MODEL_PATH
        .exists()
    ):

        raise FileNotFoundError(
            "Не найдена candidate model: "
            f"{CANDIDATE_MODEL_PATH}"
        )


    candidate_package = (
        joblib.load(
            CANDIDATE_MODEL_PATH
        )
    )


    if isinstance(
        candidate_package,
        dict,
    ):

        candidate_model = (
            candidate_package[
                "model"
            ]
        )

    else:

        candidate_model = (
            candidate_package
        )


    freeze = {
        "frozen_at_utc":
            datetime.now(
                timezone.utc
            ).isoformat(),

        "candidate_model_path":
            str(
                CANDIDATE_MODEL_PATH
            ),

        "candidate_model_sha256":
            sha256_file(
                CANDIDATE_MODEL_PATH
            ),

        "final_test_path":
            str(
                FINAL_TEST_PATH
            ),

        "final_test_sha256":
            sha256_file(
                FINAL_TEST_PATH
            ),

        "configuration": {
            "ml_threshold":
                CANDIDATE_ML_THRESHOLD,

            "w_heuristic":
                CANDIDATE_W_HEURISTIC,

            "w_ml":
                CANDIDATE_W_ML,

            "w_ti":
                CANDIDATE_W_TI,

            "screening_threshold":
                SYSTEM_SCREENING_THRESHOLD,
        },

        "rule":
            (
                "Configuration selected "
                "using validation only. "
                "No tuning is permitted "
                "after final-test results."
            ),
    }


    FREEZE_PATH.write_text(
        json.dumps(
            freeze,
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )


    print(
        "Frozen configuration written: "
        f"{FREEZE_PATH}"
    )


    print(
        "\n[1/2] "
        "Candidate ML probabilities..."
    )


    feature_frame = (
        build_feature_frame(
            final_rows
        )
    )


    candidate_probabilities = (
        candidate_model
        .predict_proba(
            feature_frame
        )[
            :,
            1,
        ]
    )


    print(
        "[2/2] "
        "Running final URL analysis..."
    )


    output_rows: list[
        dict[str, Any]
    ] = []


    for (
        index,
        row,
    ) in enumerate(
        final_rows,
        start=1,
    ):

        started = (
            time.perf_counter()
        )


        base = {
            "sample_id":
                row[
                    "sample_id"
                ],

            "true_label":
                row[
                    "true_label"
                ],

            "label":
                int(
                    row[
                        "label"
                    ]
                ),

            "source":
                row[
                    "source"
                ],

            "registered_domain":
                row[
                    "registered_domain"
                ],

            "url_sha256":
                row[
                    "url_sha256"
                ],
        }


        try:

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


            # Один реальный вызов
            # текущего Analyzer.
            #
            # Из него используем:
            # - baseline score;
            # - heuristic;
            # - тот же снимок TI.
            baseline_result = (
                analyze_url(
                    raw_url
                )
            )


            heuristic_score = int(
                baseline_result
                .heuristic_score
            )


            ti = (
                baseline_result
                .threat_intelligence
            )


            ti_matched = bool(
                ti.matched
            )


            ti_score = (
                None

                if ti.risk_score
                is None

                else int(
                    round(
                        float(
                            ti.risk_score
                        )
                    )
                )
            )


            candidate_probability = (
                float(
                    candidate_probabilities[
                        index - 1
                    ]
                )
            )


            (
                candidate_final_score,
                candidate_trust_adjustment,
                candidate_ml_risk,
            ) = calculate_candidate_score(
                heuristic_score=(
                    heuristic_score
                ),

                ml_probability=(
                    candidate_probability
                ),

                ti_score=(
                    ti_score
                ),

                ti_matched=(
                    ti_matched
                ),

                normalized_url=(
                    normalized
                ),
            )


            candidate_prediction = int(
                candidate_final_score
                >= SYSTEM_SCREENING_THRESHOLD
            )


            baseline_final_score = int(
                baseline_result.score
            )


            baseline_prediction = int(
                baseline_final_score
                >= SYSTEM_SCREENING_THRESHOLD
            )


            elapsed_ms = (
                time.perf_counter()
                - started
            ) * 1000.0


            output = {
                **base,

                "heuristic_score":
                    heuristic_score,

                "candidate_ml_probability":
                    candidate_probability,

                "candidate_ml_threshold":
                    CANDIDATE_ML_THRESHOLD,

                "candidate_ml_risk":
                    candidate_ml_risk,

                "ti_status":
                    ti.status,

                "ti_matched":
                    ti_matched,

                "ti_risk_score":
                    (
                        ""
                        if ti_score
                        is None
                        else ti_score
                    ),

                "ti_providers":
                    "|".join(
                        ti.providers
                    ),

                "candidate_score_before_trust":
                    (
                        candidate_final_score
                        - candidate_trust_adjustment
                    ),

                "candidate_trust_adjustment":
                    candidate_trust_adjustment,

                "candidate_final_score":
                    candidate_final_score,

                "candidate_prediction":
                    candidate_prediction,

                "candidate_case":
                    classify_case(
                        int(
                            row[
                                "label"
                            ]
                        ),

                        candidate_prediction,
                    ),

                "baseline_final_score":
                    baseline_final_score,

                "baseline_prediction":
                    baseline_prediction,

                "baseline_case":
                    classify_case(
                        int(
                            row[
                                "label"
                            ]
                        ),

                        baseline_prediction,
                    ),

                "elapsed_ms":
                    round(
                        elapsed_ms,
                        3,
                    ),

                "status":
                    "completed",

                "error_type":
                    "",

                "error_message":
                    "",
            }


        except Exception as error:

            elapsed_ms = (
                time.perf_counter()
                - started
            ) * 1000.0


            output = {
                **base,

                "heuristic_score":
                    "",

                "candidate_ml_probability":
                    "",

                "candidate_ml_threshold":
                    CANDIDATE_ML_THRESHOLD,

                "candidate_ml_risk":
                    "",

                "ti_status":
                    "",

                "ti_matched":
                    "",

                "ti_risk_score":
                    "",

                "ti_providers":
                    "",

                "candidate_score_before_trust":
                    "",

                "candidate_trust_adjustment":
                    "",

                "candidate_final_score":
                    "",

                "candidate_prediction":
                    "",

                "candidate_case":
                    "",

                "baseline_final_score":
                    "",

                "baseline_prediction":
                    "",

                "baseline_case":
                    "",

                "elapsed_ms":
                    round(
                        elapsed_ms,
                        3,
                    ),

                "status":
                    "error",

                "error_type":
                    type(
                        error
                    ).__name__,

                "error_message":
                    str(
                        error
                    )[:500],
            }


        output_rows.append(
            output
        )


        if (
            index == 1
            or index == 600
            or index % 25 == 0
        ):

            error_count = sum(
                1
                for item
                in output_rows

                if (
                    item[
                        "status"
                    ]
                    != "completed"
                )
            )


            print(
                f"[{index:>4}/600] "
                f"errors={error_count}"
            )


    write_csv(
        output_rows
    )


    errors = [
        row

        for row
        in output_rows

        if (
            row[
                "status"
            ]
            != "completed"
        )
    ]


    if errors:

        print(
            "\nFINAL RUN НЕПОЛНЫЙ."
        )

        print(
            f"Errors: {len(errors)}"
        )

        print(
            "Метрики не фиксируются "
            "как итоговые."
        )


        for row in errors[:10]:

            print(
                "- "
                f"{row['sample_id']}: "
                f"{row['error_type']}: "
                f"{row['error_message']}"
            )


        return


    baseline_metrics = (
        calculate_metrics(
            output_rows,
            prefix="baseline",
        )
    )


    candidate_metrics = (
        calculate_metrics(
            output_rows,
            prefix="candidate",
        )
    )


    delta = {
        "recall":
            (
                candidate_metrics[
                    "recall"
                ]
                - baseline_metrics[
                    "recall"
                ]
            )
            * 100,

        "precision":
            (
                candidate_metrics[
                    "precision"
                ]
                - baseline_metrics[
                    "precision"
                ]
            )
            * 100,

        "fpr":
            (
                candidate_metrics[
                    "fpr"
                ]
                - baseline_metrics[
                    "fpr"
                ]
            )
            * 100,

        "f1":
            (
                candidate_metrics[
                    "f1"
                ]
                - baseline_metrics[
                    "f1"
                ]
            )
            * 100,
    }


    comparison = (
        reference_comparison(
            candidate_metrics
        )
    )


    timing = (
        timing_summary(
            output_rows
        )
    )


    metrics_report = {
        "experiment_stage":
            "T6",

        "experiment_name":
            "URL final test",

        "created_at_utc":
            datetime.now(
                timezone.utc
            ).isoformat(),

        "configuration_frozen_before_test":
            True,

        "rows":
            600,

        "phishing":
            300,

        "legitimate":
            300,

        "baseline":
            baseline_metrics,

        "frozen_candidate":
            candidate_metrics,

        "delta_candidate_vs_baseline_percentage_points":
            delta,

        "external_reference":
            REFERENCE,

        "candidate_vs_external_reference":
            comparison,

        "timing":
            timing,

        "methodology_notes": [
            (
                "The candidate configuration "
                "was selected using validation "
                "data only."
            ),

            (
                "No parameter tuning is "
                "permitted after this final "
                "test."
            ),

            (
                "Baseline and candidate use "
                "the same live threat-"
                "intelligence snapshot "
                "obtained during this run."
            ),

            (
                "External reference values "
                "come from another model and "
                "dataset and therefore are "
                "contextual rather than "
                "strictly directly comparable."
            ),

            (
                "The experimental dataset is "
                "balanced 50/50; operational "
                "precision in a real corporate "
                "stream may differ because "
                "precision depends on class "
                "prevalence."
            ),
        ],
    }


    METRICS_PATH.write_text(
        json.dumps(
            metrics_report,
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )


    write_markdown(
        baseline=(
            baseline_metrics
        ),

        candidate=(
            candidate_metrics
        ),

        delta=(
            delta
        ),

        comparison=(
            comparison
        ),

        timing=(
            timing
        ),
    )


    print(
        "\n"
        + "=" * 72
    )

    print(
        "FINAL TEST RESULTS"
    )

    print(
        "=" * 72
    )


    print(
        "\nCURRENT BASELINE"
    )

    print(
        "TP={tp} TN={tn} "
        "FP={fp} FN={fn}".format(
            **baseline_metrics
        )
    )

    print(
        "Recall:    "
        f"{format_percent(
            baseline_metrics[
                'recall'
            ]
        )}"
    )

    print(
        "FNR:       "
        f"{format_percent(
            baseline_metrics[
                'fnr'
            ]
        )}"
    )

    print(
        "Precision: "
        f"{format_percent(
            baseline_metrics[
                'precision'
            ]
        )}"
    )

    print(
        "FPR:       "
        f"{format_percent(
            baseline_metrics[
                'fpr'
            ]
        )}"
    )

    print(
        "F1:        "
        f"{format_percent(
            baseline_metrics[
                'f1'
            ]
        )}"
    )


    print(
        "\nFROZEN CANDIDATE"
    )

    print(
        "TP={tp} TN={tn} "
        "FP={fp} FN={fn}".format(
            **candidate_metrics
        )
    )

    print(
        "Recall:    "
        f"{format_percent(
            candidate_metrics[
                'recall'
            ]
        )}"
    )

    print(
        "FNR:       "
        f"{format_percent(
            candidate_metrics[
                'fnr'
            ]
        )}"
    )

    print(
        "Precision: "
        f"{format_percent(
            candidate_metrics[
                'precision'
            ]
        )}"
    )

    print(
        "FDR:       "
        f"{format_percent(
            candidate_metrics[
                'fdr'
            ]
        )}"
    )

    print(
        "FPR:       "
        f"{format_percent(
            candidate_metrics[
                'fpr'
            ]
        )}"
    )

    print(
        "F1:        "
        f"{format_percent(
            candidate_metrics[
                'f1'
            ]
        )}"
    )


    print(
        "\nDELTA vs BASELINE"
    )

    print(
        "Recall:    "
        f"{delta['recall']:+.2f} p.p."
    )

    print(
        "Precision: "
        f"{delta['precision']:+.2f} p.p."
    )

    print(
        "FPR:       "
        f"{delta['fpr']:+.2f} p.p."
    )

    print(
        "F1:        "
        f"{delta['f1']:+.2f} p.p."
    )


    print(
        "\nEXTERNAL REFERENCE COMPARISON"
    )

    print(
        "Recall:    "
        f"{format_percent(
            candidate_metrics[
                'recall'
            ]
        )}"
        " vs "
        f"{format_percent(
            REFERENCE[
                'recall'
            ]
        )}"
        " | Δ="
        f"{comparison[
            'recall'
        ][
            'delta_percentage_points'
        ]:+.2f} p.p."
    )

    print(
        "Precision: "
        f"{format_percent(
            candidate_metrics[
                'precision'
            ]
        )}"
        " vs "
        f"{format_percent(
            REFERENCE[
                'precision'
            ]
        )}"
        " | Δ="
        f"{comparison[
            'precision'
        ][
            'delta_percentage_points'
        ]:+.2f} p.p."
    )

    print(
        "F1:        "
        f"{format_percent(
            candidate_metrics[
                'f1'
            ]
        )}"
        " vs "
        f"{format_percent(
            REFERENCE[
                'f1'
            ]
        )}"
        " | Δ="
        f"{comparison[
            'f1'
        ][
            'delta_percentage_points'
        ]:+.2f} p.p."
    )


    print(
        "\nTIMING"
    )

    print(
        "Mean:   "
        f"{format_number(
            timing[
                'mean_ms'
            ]
        )} ms"
    )

    print(
        "Median: "
        f"{format_number(
            timing[
                'median_ms'
            ]
        )} ms"
    )

    print(
        "P95:    "
        f"{format_number(
            timing[
                'p95_ms'
            ]
        )} ms"
    )


    print(
        f"\nPredictions: "
        f"{PREDICTIONS_PATH}"
    )

    print(
        f"Metrics:     "
        f"{METRICS_PATH}"
    )

    print(
        f"Summary:     "
        f"{SUMMARY_PATH}"
    )


    print(
        "\n"
        + "=" * 72
    )

    print(
        "FINAL TEST ЗАВЕРШЁН."
    )

    print(
        "ПАРАМЕТРЫ URL "
        "БОЛЬШЕ НЕ ПЕРЕНАСТРАИВАЕМ."
    )

    print(
        "=" * 72
    )


if __name__ == "__main__":
    main()