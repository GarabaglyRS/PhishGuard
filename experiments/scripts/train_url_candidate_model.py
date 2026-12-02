from __future__ import annotations

import csv
import hashlib
import json
import sys

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd

from sklearn.base import clone
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    precision_recall_curve,
)
from sklearn.model_selection import GroupShuffleSplit
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler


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

from app.analyzers.url.ml_features import (  # noqa: E402
    FEATURE_NAMES_NO_HTTPS,
    build_feature_frame,
    extract_ml_features,
)

from app.analyzers.url.normalizer import (  # noqa: E402
    normalize_url,
)

from app.services.risk_engine import (  # noqa: E402
    calculate_combined_url_risk,
)


EXPERIMENT_ROOT = (
    PROJECT_ROOT
    / "experiments"
)

OLD_DATASET_PATH = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "url_dataset_clean.csv"
)

ADAPTATION_PATH = (
    EXPERIMENT_ROOT
    / "data"
    / "prepared"
    / "url_model_adaptation_train.csv"
)

VALIDATION_PATH = (
    EXPERIMENT_ROOT
    / "data"
    / "prepared"
    / "url_validation.csv"
)

MANIFEST_PATH = (
    EXPERIMENT_ROOT
    / "data"
    / "manifests"
    / "url_dataset_manifest.csv"
)

TELEMETRY_PATH = (
    EXPERIMENT_ROOT
    / "results"
    / "url_validation_component_telemetry.csv"
)

CANDIDATE_DIR = (
    EXPERIMENT_ROOT
    / "models"
    / "url"
)

RESULTS_DIR = (
    EXPERIMENT_ROOT
    / "results"
)

CANDIDATE_MODEL_PATH = (
    CANDIDATE_DIR
    / "phishing_url_model_candidate.joblib"
)

PREDICTIONS_PATH = (
    RESULTS_DIR
    / "url_candidate_validation_predictions.csv"
)

REPORT_PATH = (
    RESULTS_DIR
    / "url_candidate_model_validation.json"
)


RANDOM_STATE = 42

INTERNAL_VALIDATION_SIZE = 0.20

SYSTEM_SCREENING_THRESHOLD = 25


PREDICTION_FIELDS = [
    "sample_id",
    "true_label",
    "label",
    "registered_domain",

    "candidate_ml_probability",
    "candidate_ml_threshold",

    "heuristic_score",

    "ti_matched",
    "ti_risk_score",

    "score_before_trust",
    "trust_adjustment",

    "candidate_final_score",
    "candidate_prediction",
    "candidate_case",

    "baseline_final_score",
    "baseline_prediction",
    "baseline_case",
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


def calculate_metrics(
    *,
    y_true: np.ndarray,
    predictions: np.ndarray,
) -> dict[str, Any]:

    (
        tn,
        fp,
        fn,
        tp,
    ) = confusion_matrix(
        y_true,
        predictions,
        labels=[
            0,
            1,
        ],
    ).ravel()


    recall = safe_divide(
        int(
            tp
        ),
        int(
            tp + fn
        ),
    )


    precision = safe_divide(
        int(
            tp
        ),
        int(
            tp + fp
        ),
    )


    fpr = safe_divide(
        int(
            fp
        ),
        int(
            fp + tn
        ),
    )


    fnr = safe_divide(
        int(
            fn
        ),
        int(
            tp + fn
        ),
    )


    fdr = safe_divide(
        int(
            fp
        ),
        int(
            tp + fp
        ),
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
            int(
                tp
            ),

        "tn":
            int(
                tn
            ),

        "fp":
            int(
                fp
            ),

        "fn":
            int(
                fn
            ),

        "accuracy":
            float(
                accuracy_score(
                    y_true,
                    predictions,
                )
            ),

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

        "f1":
            f1,
    }


def choose_f1_threshold(
    y_true: np.ndarray,
    probabilities: np.ndarray,
) -> float:

    (
        precision,
        recall,
        thresholds,
    ) = precision_recall_curve(
        y_true,
        probabilities,
    )


    if len(
        thresholds
    ) == 0:

        return 0.50


    precision = (
        precision[:-1]
    )

    recall = (
        recall[:-1]
    )


    denominator = (
        precision
        + recall
    )


    f1_values = np.divide(
        2
        * precision
        * recall,

        denominator,

        out=np.zeros_like(
            denominator
        ),

        where=(
            denominator
            != 0
        ),
    )


    best_index = int(
        np.nanargmax(
            f1_values
        )
    )


    return float(
        thresholds[
            best_index
        ]
    )


def select_group_split(
    *,
    y: np.ndarray,
    groups: np.ndarray,
    target_test_size: float,
    random_state: int,
    attempts: int = 25,
) -> tuple[
    np.ndarray,
    np.ndarray,
]:

    splitter = GroupShuffleSplit(
        n_splits=attempts,

        test_size=(
            target_test_size
        ),

        random_state=(
            random_state
        ),
    )


    overall_positive_rate = (
        float(
            y.mean()
        )
    )


    placeholder = np.zeros(
        len(
            y
        ),
        dtype=np.uint8,
    )


    best_split = None

    best_score = (
        float(
            "inf"
        )
    )


    for (
        train_indices,
        validation_indices,
    ) in splitter.split(
        placeholder,
        y,
        groups,
    ):

        validation_fraction = (
            len(
                validation_indices
            )
            / len(
                y
            )
        )


        validation_positive_rate = (
            float(
                y[
                    validation_indices
                ].mean()
            )
        )


        split_score = (
            2.0
            * abs(
                validation_fraction
                - target_test_size
            )
            + abs(
                validation_positive_rate
                - overall_positive_rate
            )
        )


        if (
            split_score
            < best_score
        ):

            best_score = (
                split_score
            )

            best_split = (
                train_indices,
                validation_indices,
            )


    if best_split is None:

        raise RuntimeError(
            "Не удалось сформировать "
            "grouped split."
        )


    return best_split


def build_features_from_urls(
    data: pd.DataFrame,
    *,
    column: str,
    title: str,
) -> pd.DataFrame:

    matrix = np.empty(
        (
            len(
                data
            ),
            len(
                FEATURE_NAMES_NO_HTTPS
            ),
        ),
        dtype=np.float32,
    )


    for (
        position,
        raw_url,
    ) in enumerate(
        data[
            column
        ].astype(
            str
        ),
        start=0,
    ):

        normalized = (
            normalize_url(
                raw_url
            )
        )


        features = (
            extract_ml_features(
                normalized
            )
        )


        matrix[
            position
        ] = [
            features[
                name
            ]
            for name
            in FEATURE_NAMES_NO_HTTPS
        ]


        if (
            position > 0
            and position
            % 2500
            == 0
        ):

            print(
                f"{title}: "
                f"{position}/"
                f"{len(data)}"
            )


    return pd.DataFrame(
        matrix,

        columns=(
            FEATURE_NAMES_NO_HTTPS
        ),
    )


def load_holdout_domains(
) -> set[str]:

    data = pd.read_csv(
        MANIFEST_PATH
    )


    return set(
        data[
            "registered_domain"
        ]
        .astype(
            str
        )
        .str.strip()
        .str.lower()
    )


def load_telemetry(
) -> dict[
    str,
    dict[str, str],
]:

    with TELEMETRY_PATH.open(
        "r",
        encoding="utf-8-sig",
        newline="",
    ) as file:

        rows = list(
            csv.DictReader(
                file
            )
        )


    result = {}


    for row in rows:

        if (
            row.get(
                "status"
            )
            != "completed"
        ):

            raise RuntimeError(
                "Telemetry содержит "
                "ошибочные строки."
            )


        result[
            row[
                "sample_id"
            ]
        ] = row


    return result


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


def evaluate_full_system(
    *,
    validation: pd.DataFrame,
    probabilities: np.ndarray,
    ml_threshold: float,
    telemetry: dict[
        str,
        dict[str, str],
    ],
) -> tuple[
    dict[str, Any],
    dict[str, Any],
    list[
        dict[str, Any]
    ],
]:

    candidate_predictions = []

    baseline_predictions = []

    output_rows = []


    for (
        index,
        row,
    ) in enumerate(
        validation.itertuples(
            index=False
        )
    ):

        sample_id = str(
            row.sample_id
        )

        label = int(
            row.label
        )

        probability = float(
            probabilities[
                index
            ]
        )


        old = telemetry[
            sample_id
        ]


        heuristic_score = int(
            round(
                float(
                    old[
                        "heuristic_score"
                    ]
                )
            )
        )


        ti_matched = (
            parse_bool(
                old.get(
                    "ti_matched",
                    "",
                )
            )
        )


        ti_raw = str(
            old.get(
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


        score_before_trust = (
            calculate_combined_url_risk(
                heuristic_score=(
                    heuristic_score
                ),

                ml_probability=(
                    probability
                ),

                ml_threshold=(
                    ml_threshold
                ),

                threat_intelligence_score=(
                    ti_score
                ),
            )
        )


        normalized = normalize_url(
            str(
                row.url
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
                        normalized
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
                (
                    score_before_trust
                    + trust_adjustment
                ),
                100,
            ),
        )


        candidate_prediction = int(
            final_score
            >= SYSTEM_SCREENING_THRESHOLD
        )


        baseline_score = int(
            round(
                float(
                    old[
                        "rerun_score"
                    ]
                )
            )
        )


        baseline_prediction = int(
            baseline_score
            >= SYSTEM_SCREENING_THRESHOLD
        )


        candidate_predictions.append(
            candidate_prediction
        )

        baseline_predictions.append(
            baseline_prediction
        )


        output_rows.append(
            {
                "sample_id":
                    sample_id,

                "true_label":
                    row.true_label,

                "label":
                    label,

                "registered_domain":
                    row.registered_domain,

                "candidate_ml_probability":
                    probability,

                "candidate_ml_threshold":
                    ml_threshold,

                "heuristic_score":
                    heuristic_score,

                "ti_matched":
                    ti_matched,

                "ti_risk_score":
                    (
                        ""
                        if ti_score
                        is None
                        else ti_score
                    ),

                "score_before_trust":
                    score_before_trust,

                "trust_adjustment":
                    trust_adjustment,

                "candidate_final_score":
                    final_score,

                "candidate_prediction":
                    candidate_prediction,

                "candidate_case":
                    classify_case(
                        label,
                        candidate_prediction,
                    ),

                "baseline_final_score":
                    baseline_score,

                "baseline_prediction":
                    baseline_prediction,

                "baseline_case":
                    classify_case(
                        label,
                        baseline_prediction,
                    ),
            }
        )


    y_true = (
        validation[
            "label"
        ]
        .astype(
            np.int8
        )
        .to_numpy()
    )


    candidate_metrics = (
        calculate_metrics(
            y_true=(
                y_true
            ),

            predictions=np.array(
                candidate_predictions,
                dtype=np.int8,
            ),
        )
    )


    baseline_metrics = (
        calculate_metrics(
            y_true=(
                y_true
            ),

            predictions=np.array(
                baseline_predictions,
                dtype=np.int8,
            ),
        )
    )


    return (
        candidate_metrics,
        baseline_metrics,
        output_rows,
    )


def write_predictions(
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
                PREDICTION_FIELDS
            ),

            extrasaction=(
                "ignore"
            ),
        )


        writer.writeheader()

        writer.writerows(
            rows
        )


def main() -> None:

    CANDIDATE_DIR.mkdir(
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
        "T5.4 — TRAIN FRESH "
        "URL LR CANDIDATE"
    )

    print(
        "=" * 72
    )


    print(
        "\nРабочая модель "
        "НЕ перезаписывается."
    )

    print(
        "Final test "
        "НЕ используется."
    )

    print(
        "Архитектура: "
        "Logistic Regression "
        "без HTTPS-признака.\n"
    )


    old_data = pd.read_csv(
        OLD_DATASET_PATH
    )

    adaptation = pd.read_csv(
        ADAPTATION_PATH
    )

    validation = pd.read_csv(
        VALIDATION_PATH
    )


    holdout_domains = (
        load_holdout_domains()
    )


    old_domains = set(
        old_data[
            "registered_domain"
        ]
        .astype(
            str
        )
        .str.strip()
        .str.lower()
    )


    adaptation_domains = set(
        adaptation[
            "registered_domain"
        ]
        .astype(
            str
        )
        .str.strip()
        .str.lower()
    )


    if (
        old_domains
        & holdout_domains
    ):

        raise RuntimeError(
            "Old training dataset "
            "пересекается с holdout."
        )


    if (
        adaptation_domains
        & holdout_domains
    ):

        raise RuntimeError(
            "Adaptation dataset "
            "пересекается с holdout."
        )


    if (
        old_domains
        & adaptation_domains
    ):

        raise RuntimeError(
            "Old/adaptation domains "
            "пересекаются."
        )


    print(
        f"Old rows: "
        f"{len(old_data)}"
    )

    print(
        f"Adaptation rows: "
        f"{len(adaptation)}"
    )

    print(
        f"External validation: "
        f"{len(validation)}"
    )

    print(
        "Holdout overlap: 0"
    )


    print(
        "\n[1/5] "
        "Старые ML-признаки..."
    )


    old_features = (
        build_feature_frame(
            old_data
        )[
            FEATURE_NAMES_NO_HTTPS
        ]
    )


    print(
        "\n[2/5] "
        "Свежие ML-признаки..."
    )


    adaptation_features = (
        build_features_from_urls(
            adaptation,

            column=(
                "original_url"
            ),

            title=(
                "Adaptation"
            ),
        )
    )


    features = pd.concat(
        [
            old_features,
            adaptation_features,
        ],

        ignore_index=True,
    )


    y = np.concatenate(
        [
            old_data[
                "label"
            ]
            .astype(
                np.int8
            )
            .to_numpy(),

            adaptation[
                "label"
            ]
            .astype(
                np.int8
            )
            .to_numpy(),
        ]
    )


    groups = np.concatenate(
        [
            old_data[
                "registered_domain"
            ]
            .astype(
                str
            )
            .to_numpy(),

            adaptation[
                "registered_domain"
            ]
            .astype(
                str
            )
            .to_numpy(),
        ]
    )


    print(
        "\n[3/5] "
        "Internal grouped validation..."
    )


    (
        train_indices,
        internal_val_indices,
    ) = select_group_split(
        y=y,

        groups=groups,

        target_test_size=(
            INTERNAL_VALIDATION_SIZE
        ),

        random_state=(
            RANDOM_STATE
        ),
    )


    template = Pipeline(
        steps=[
            (
                "scaler",
                StandardScaler(),
            ),

            (
                "classifier",
                LogisticRegression(
                    max_iter=2000,

                    class_weight=(
                        "balanced"
                    ),

                    solver="lbfgs",

                    random_state=(
                        RANDOM_STATE
                    ),
                ),
            ),
        ]
    )


    temporary_model = clone(
        template
    )


    temporary_model.fit(
        features.iloc[
            train_indices
        ],

        y[
            train_indices
        ],
    )


    internal_probabilities = (
        temporary_model
        .predict_proba(
            features.iloc[
                internal_val_indices
            ]
        )[
            :,
            1,
        ]
    )


    candidate_threshold = (
        choose_f1_threshold(
            y[
                internal_val_indices
            ],

            internal_probabilities,
        )
    )


    internal_predictions = (
        internal_probabilities
        >= candidate_threshold
    ).astype(
        np.int8
    )


    internal_metrics = (
        calculate_metrics(
            y_true=y[
                internal_val_indices
            ],

            predictions=(
                internal_predictions
            ),
        )
    )


    print(
        "Candidate ML threshold: "
        f"{candidate_threshold:.6f}"
    )


    print(
        "Internal Recall="
        f"{format_percent(
            internal_metrics[
                'recall'
            ]
        )}"
        " | Precision="
        f"{format_percent(
            internal_metrics[
                'precision'
            ]
        )}"
        " | FPR="
        f"{format_percent(
            internal_metrics[
                'fpr'
            ]
        )}"
        " | F1="
        f"{format_percent(
            internal_metrics[
                'f1'
            ]
        )}"
    )


    print(
        "\n[4/5] "
        "Обучаем candidate "
        "на всех разрешённых данных..."
    )


    candidate_model = clone(
        template
    )


    candidate_model.fit(
        features,
        y,
    )


    print(
        "\n[5/5] "
        "Проверяем на 400 validation URL..."
    )


    validation_features = (
        build_features_from_urls(
            validation,

            column="url",

            title=(
                "Validation"
            ),
        )
    )


    probabilities = (
        candidate_model
        .predict_proba(
            validation_features
        )[
            :,
            1,
        ]
    )


    y_validation = (
        validation[
            "label"
        ]
        .astype(
            np.int8
        )
        .to_numpy()
    )


    ml_predictions = (
        probabilities
        >= candidate_threshold
    ).astype(
        np.int8
    )


    ml_metrics = (
        calculate_metrics(
            y_true=(
                y_validation
            ),

            predictions=(
                ml_predictions
            ),
        )
    )


    telemetry = (
        load_telemetry()
    )


    (
        candidate_system,
        baseline_system,
        prediction_rows,
    ) = evaluate_full_system(
        validation=(
            validation
        ),

        probabilities=(
            probabilities
        ),

        ml_threshold=(
            candidate_threshold
        ),

        telemetry=(
            telemetry
        ),
    )


    delta = {
        "recall":
            (
                candidate_system[
                    "recall"
                ]
                - baseline_system[
                    "recall"
                ]
            )
            * 100,

        "precision":
            (
                candidate_system[
                    "precision"
                ]
                - baseline_system[
                    "precision"
                ]
            )
            * 100,

        "fpr":
            (
                candidate_system[
                    "fpr"
                ]
                - baseline_system[
                    "fpr"
                ]
            )
            * 100,

        "f1":
            (
                candidate_system[
                    "f1"
                ]
                - baseline_system[
                    "f1"
                ]
            )
            * 100,
    }


    accepted = bool(
        candidate_system[
            "recall"
        ]
        >= baseline_system[
            "recall"
        ]

        and candidate_system[
            "f1"
        ]
        > baseline_system[
            "f1"
        ]

        and candidate_system[
            "fpr"
        ]
        < baseline_system[
            "fpr"
        ]
    )


    trained_at = (
        datetime.now(
            timezone.utc
        ).isoformat()
    )


    model_package = {
        "model":
            candidate_model,

        "model_name":
            "logistic_regression",

        "feature_set":
            "without_https",

        "feature_names":
            FEATURE_NAMES_NO_HTTPS,

        "decision_threshold":
            float(
                candidate_threshold
            ),

        "trained_at":
            trained_at,

        "analyzer_version":
            "url-ml-candidate-1.1",

        "training_strategy":
            (
                "old_clean_plus_"
                "fresh_adaptation"
            ),

        "dataset_rows":
            int(
                len(
                    y
                )
            ),

        "dataset_domains":
            int(
                len(
                    set(
                        groups
                    )
                )
            ),

        "random_state":
            RANDOM_STATE,

        "internal_validation_metrics":
            internal_metrics,

        "external_validation_ml_metrics":
            ml_metrics,

        "external_validation_system_metrics":
            candidate_system,
    }


    joblib.dump(
        model_package,
        CANDIDATE_MODEL_PATH,
    )


    write_predictions(
        prediction_rows
    )


    report = {
        "experiment_stage":
            "T5.4",

        "created_at_utc":
            trained_at,

        "final_test_used":
            False,

        "architecture_changed":
            False,

        "old_training_rows":
            int(
                len(
                    old_data
                )
            ),

        "adaptation_rows":
            int(
                len(
                    adaptation
                )
            ),

        "combined_rows":
            int(
                len(
                    y
                )
            ),

        "candidate_threshold":
            float(
                candidate_threshold
            ),

        "internal_validation":
            internal_metrics,

        "external_validation": {
            "candidate_ml_only":
                ml_metrics,

            "baseline_full_system":
                baseline_system,

            "candidate_full_system":
                candidate_system,

            "delta_percentage_points":
                delta,

            "accepted_for_next_stage":
                accepted,
        },

        "integrity": {
            "holdout_overlap":
                0,

            "old_dataset_sha256":
                sha256_file(
                    OLD_DATASET_PATH
                ),

            "adaptation_sha256":
                sha256_file(
                    ADAPTATION_PATH
                ),

            "validation_sha256":
                sha256_file(
                    VALIDATION_PATH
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
        "EXTERNAL VALIDATION COMPARISON"
    )

    print(
        "=" * 72
    )


    print(
        "\nCURRENT FULL SYSTEM"
    )

    print(
        "TP={tp} TN={tn} "
        "FP={fp} FN={fn}".format(
            **baseline_system
        )
    )

    print(
        "Recall="
        f"{format_percent(
            baseline_system[
                'recall'
            ]
        )}"
        " | Precision="
        f"{format_percent(
            baseline_system[
                'precision'
            ]
        )}"
        " | FPR="
        f"{format_percent(
            baseline_system[
                'fpr'
            ]
        )}"
        " | F1="
        f"{format_percent(
            baseline_system[
                'f1'
            ]
        )}"
    )


    print(
        "\nCANDIDATE ML ONLY"
    )

    print(
        "TP={tp} TN={tn} "
        "FP={fp} FN={fn}".format(
            **ml_metrics
        )
    )

    print(
        "Recall="
        f"{format_percent(
            ml_metrics[
                'recall'
            ]
        )}"
        " | Precision="
        f"{format_percent(
            ml_metrics[
                'precision'
            ]
        )}"
        " | FPR="
        f"{format_percent(
            ml_metrics[
                'fpr'
            ]
        )}"
        " | F1="
        f"{format_percent(
            ml_metrics[
                'f1'
            ]
        )}"
    )


    print(
        "\nCANDIDATE FULL SYSTEM"
    )

    print(
        "TP={tp} TN={tn} "
        "FP={fp} FN={fn}".format(
            **candidate_system
        )
    )

    print(
        "Recall="
        f"{format_percent(
            candidate_system[
                'recall'
            ]
        )}"
        " | Precision="
        f"{format_percent(
            candidate_system[
                'precision'
            ]
        )}"
        " | FPR="
        f"{format_percent(
            candidate_system[
                'fpr'
            ]
        )}"
        " | F1="
        f"{format_percent(
            candidate_system[
                'f1'
            ]
        )}"
    )


    print(
        "\nDELTA CANDIDATE vs BASELINE"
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
        "\nAccepted for next stage: "
        f"{'YES' if accepted else 'NO'}"
    )


    print(
        f"\nCandidate model: "
        f"{CANDIDATE_MODEL_PATH}"
    )

    print(
        f"Predictions: "
        f"{PREDICTIONS_PATH}"
    )

    print(
        f"Report: "
        f"{REPORT_PATH}"
    )


    print(
        "\nРабочая "
        "phishing_url_model.joblib "
        "НЕ изменена."
    )

    print(
        "Final test по-прежнему "
        "НЕ использован."
    )


if __name__ == "__main__":
    main()