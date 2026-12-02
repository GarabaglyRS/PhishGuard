from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from sklearn.base import clone
from sklearn.ensemble import (
    RandomForestClassifier,
)
from sklearn.linear_model import (
    LogisticRegression,
)
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    confusion_matrix,
    f1_score,
    precision_recall_curve,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import (
    GroupShuffleSplit,
)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import (
    StandardScaler,
)

from app.analyzers.url.ml_features import (
    FEATURE_NAMES_NO_HTTPS,
    FEATURE_NAMES_WITH_HTTPS,
    build_feature_frame,
)


PROJECT_ROOT = Path(__file__).resolve().parents[1]

DATASET_PATH = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "url_dataset_clean.csv"
)

MODEL_DIR = (
    PROJECT_ROOT
    / "models"
    / "url"
)

REPORT_DIR = (
    PROJECT_ROOT
    / "reports"
    / "ml"
)

MODEL_PATH = (
    MODEL_DIR
    / "phishing_url_model.joblib"
)

METRICS_PATH = (
    REPORT_DIR
    / "url_model_metrics.json"
)

COMPARISON_PATH = (
    REPORT_DIR
    / "url_model_comparison.csv"
)

SPLITS_PATH = (
    REPORT_DIR
    / "url_split_assignments.csv"
)

RANDOM_STATE = 42


def select_group_split(
    *,
    y: np.ndarray,
    groups: np.ndarray,
    target_test_size: float,
    random_state: int,
    attempts: int = 25,
) -> tuple[np.ndarray, np.ndarray]:
    """
    Выбирает один из нескольких групповых разбиений.

    Домены не пересекаются, а выбранный вариант
    старается сохранить размер и долю phishing.
    """

    splitter = GroupShuffleSplit(
        n_splits=attempts,
        test_size=target_test_size,
        random_state=random_state,
    )

    overall_positive_rate = float(
        y.mean()
    )

    best_split: tuple[
        np.ndarray,
        np.ndarray,
    ] | None = None

    best_score = float("inf")

    placeholder = np.zeros(
        len(y),
        dtype=np.uint8,
    )

    for train_indices, test_indices in splitter.split(
        placeholder,
        y,
        groups,
    ):
        test_fraction = (
            len(test_indices)
            / len(y)
        )

        test_positive_rate = float(
            y[test_indices].mean()
        )

        split_score = (
            2.0
            * abs(
                test_fraction
                - target_test_size
            )
            + abs(
                test_positive_rate
                - overall_positive_rate
            )
        )

        if split_score < best_score:
            best_score = split_score

            best_split = (
                train_indices,
                test_indices,
            )

    if best_split is None:
        raise RuntimeError(
            "Не удалось сформировать "
            "групповое разбиение."
        )

    return best_split


def choose_f1_threshold(
    y_true: np.ndarray,
    probabilities: np.ndarray,
) -> float:
    """
    Выбирает порог по максимуму F1
    на валидационной выборке.
    """

    precision, recall, thresholds = (
        precision_recall_curve(
            y_true,
            probabilities,
        )
    )

    if len(thresholds) == 0:
        return 0.5

    precision = precision[:-1]
    recall = recall[:-1]

    denominator = (
        precision + recall
    )

    f1_values = np.divide(
        2 * precision * recall,
        denominator,
        out=np.zeros_like(
            denominator
        ),
        where=denominator != 0,
    )

    best_index = int(
        np.nanargmax(f1_values)
    )

    return float(
        thresholds[best_index]
    )


def calculate_metrics(
    *,
    y_true: np.ndarray,
    probabilities: np.ndarray,
    threshold: float,
) -> dict[str, object]:
    """
    Рассчитывает основные метрики
    бинарной классификации.
    """

    predictions = (
        probabilities >= threshold
    ).astype(int)

    tn, fp, fn, tp = confusion_matrix(
        y_true,
        predictions,
        labels=[0, 1],
    ).ravel()

    return {
        "threshold": round(
            float(threshold),
            6,
        ),
        "accuracy": round(
            float(
                accuracy_score(
                    y_true,
                    predictions,
                )
            ),
            6,
        ),
        "precision": round(
            float(
                precision_score(
                    y_true,
                    predictions,
                    zero_division=0,
                )
            ),
            6,
        ),
        "recall": round(
            float(
                recall_score(
                    y_true,
                    predictions,
                    zero_division=0,
                )
            ),
            6,
        ),
        "f1": round(
            float(
                f1_score(
                    y_true,
                    predictions,
                    zero_division=0,
                )
            ),
            6,
        ),
        "roc_auc": round(
            float(
                roc_auc_score(
                    y_true,
                    probabilities,
                )
            ),
            6,
        ),
        "average_precision": round(
            float(
                average_precision_score(
                    y_true,
                    probabilities,
                )
            ),
            6,
        ),
        "confusion_matrix": {
            "true_negative": int(tn),
            "false_positive": int(fp),
            "false_negative": int(fn),
            "true_positive": int(tp),
        },
    }


def create_model_templates() -> dict[
    str,
    object,
]:
    """
    Создаёт сравниваемые модели.
    """

    return {
        "logistic_regression": Pipeline(
            steps=[
                (
                    "scaler",
                    StandardScaler(),
                ),
                (
                    "classifier",
                    LogisticRegression(
                        max_iter=2_000,
                        class_weight="balanced",
                        solver="lbfgs",
                        random_state=(
                            RANDOM_STATE
                        ),
                    ),
                ),
            ]
        ),
        "random_forest": (
            RandomForestClassifier(
                n_estimators=250,
                max_depth=24,
                min_samples_leaf=2,
                max_features="sqrt",
                class_weight=(
                    "balanced_subsample"
                ),
                n_jobs=-1,
                random_state=RANDOM_STATE,
            )
        ),
    }


def train_models() -> None:
    """
    Обучает четыре экспериментальных варианта:

    1. Logistic Regression с HTTPS-признаком.
    2. Logistic Regression без HTTPS-признака.
    3. Random Forest с HTTPS-признаком.
    4. Random Forest без HTTPS-признака.

    Для внедрения выбирается лучшая модель
    среди вариантов без HTTPS-признака.
    """

    if not DATASET_PATH.exists():
        raise FileNotFoundError(
            "Сначала запусти "
            "python scripts/prepare_dataset.py"
        )

    MODEL_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    REPORT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    data = pd.read_csv(
        DATASET_PATH
    )

    required_columns = {
        "original_url",
        "normalized_url",
        "registered_domain",
        "label",
    }

    missing_columns = (
        required_columns
        - set(data.columns)
    )

    if missing_columns:
        raise ValueError(
            "В очищенном датасете "
            "отсутствуют столбцы: "
            + ", ".join(
                sorted(missing_columns)
            )
        )

    y = data["label"].astype(
        np.int8
    ).to_numpy()

    groups = (
        data["registered_domain"]
        .astype(str)
        .to_numpy()
    )

    print(
        "Извлечение ML-признаков..."
    )

    features_with_https = (
        build_feature_frame(
            data
        )
    )

    train_validation_indices, test_indices = (
        select_group_split(
            y=y,
            groups=groups,
            target_test_size=0.20,
            random_state=RANDOM_STATE,
        )
    )

    local_train_indices, local_validation_indices = (
        select_group_split(
            y=y[
                train_validation_indices
            ],
            groups=groups[
                train_validation_indices
            ],
            target_test_size=0.20,
            random_state=(
                RANDOM_STATE + 1
            ),
        )
    )

    train_indices = (
        train_validation_indices[
            local_train_indices
        ]
    )

    validation_indices = (
        train_validation_indices[
            local_validation_indices
        ]
    )

    train_domains = set(
        groups[train_indices]
    )

    validation_domains = set(
        groups[validation_indices]
    )

    test_domains = set(
        groups[test_indices]
    )

    if train_domains & validation_domains:
        raise RuntimeError(
            "Домены train и validation "
            "пересекаются."
        )

    if train_domains & test_domains:
        raise RuntimeError(
            "Домены train и test пересекаются."
        )

    if validation_domains & test_domains:
        raise RuntimeError(
            "Домены validation и test "
            "пересекаются."
        )

    split_labels = np.full(
        len(data),
        "",
        dtype=object,
    )

    split_labels[
        train_indices
    ] = "train"

    split_labels[
        validation_indices
    ] = "validation"

    split_labels[
        test_indices
    ] = "test"

    split_report = data[
        [
            "normalized_url",
            "registered_domain",
            "label",
        ]
    ].copy()

    split_report["split"] = (
        split_labels
    )

    split_report.to_csv(
        SPLITS_PATH,
        index=False,
        encoding="utf-8",
    )

    feature_sets = {
        "with_https": (
            FEATURE_NAMES_WITH_HTTPS
        ),
        "without_https": (
            FEATURE_NAMES_NO_HTTPS
        ),
    }

    model_templates = (
        create_model_templates()
    )

    candidate_results: list[
        dict[str, object]
    ] = []

    trained_candidates: dict[
        tuple[str, str],
        object,
    ] = {}

    candidate_thresholds: dict[
        tuple[str, str],
        float,
    ] = {}

    for feature_set_name, feature_names in (
        feature_sets.items()
    ):
        current_features = (
            features_with_https[
                feature_names
            ]
        )

        for model_name, template in (
            model_templates.items()
        ):
            print(
                "\n"
                + "=" * 70
            )

            print(
                f"Обучение: {model_name}, "
                f"набор: {feature_set_name}"
            )

            model = clone(
                template
            )

            model.fit(
                current_features.iloc[
                    train_indices
                ],
                y[train_indices],
            )

            validation_probabilities = (
                model.predict_proba(
                    current_features.iloc[
                        validation_indices
                    ]
                )[:, 1]
            )

            threshold = (
                choose_f1_threshold(
                    y[
                        validation_indices
                    ],
                    validation_probabilities,
                )
            )

            test_probabilities = (
                model.predict_proba(
                    current_features.iloc[
                        test_indices
                    ]
                )[:, 1]
            )

            validation_metrics = (
                calculate_metrics(
                    y_true=y[
                        validation_indices
                    ],
                    probabilities=(
                        validation_probabilities
                    ),
                    threshold=threshold,
                )
            )

            test_metrics = (
                calculate_metrics(
                    y_true=y[
                        test_indices
                    ],
                    probabilities=(
                        test_probabilities
                    ),
                    threshold=threshold,
                )
            )

            candidate_result = {
                "model_name": model_name,
                "feature_set": (
                    feature_set_name
                ),
                "feature_count": len(
                    feature_names
                ),
                "validation": (
                    validation_metrics
                ),
                "test": test_metrics,
            }

            candidate_results.append(
                candidate_result
            )

            trained_candidates[
                (
                    model_name,
                    feature_set_name,
                )
            ] = model

            candidate_thresholds[
                (
                    model_name,
                    feature_set_name,
                )
            ] = threshold

            print(
                "Validation F1:",
                validation_metrics["f1"],
            )

            print(
                "Test F1:",
                test_metrics["f1"],
            )

            print(
                "Test Average Precision:",
                test_metrics[
                    "average_precision"
                ],
            )

    deployment_candidates = [
        result
        for result in candidate_results
        if result["feature_set"]
        == "without_https"
    ]

    selected_result = max(
        deployment_candidates,
        key=lambda result: (
            result["validation"][
                "average_precision"
            ],
            result["validation"]["f1"],
        ),
    )

    selected_key = (
        selected_result["model_name"],
        selected_result["feature_set"],
    )

    selected_threshold = (
        candidate_thresholds[
            selected_key
        ]
    )

    selected_feature_names = (
        FEATURE_NAMES_NO_HTTPS
    )

    selected_template = (
        model_templates[
            selected_result[
                "model_name"
            ]
        ]
    )

    final_model = clone(
        selected_template
    )

    train_and_validation_indices = (
        np.concatenate(
            [
                train_indices,
                validation_indices,
            ]
        )
    )

    final_model.fit(
        features_with_https[
            selected_feature_names
        ].iloc[
            train_and_validation_indices
        ],
        y[
            train_and_validation_indices
        ],
    )

    final_test_probabilities = (
        final_model.predict_proba(
            features_with_https[
                selected_feature_names
            ].iloc[
                test_indices
            ]
        )[:, 1]
    )

    final_test_metrics = (
        calculate_metrics(
            y_true=y[
                test_indices
            ],
            probabilities=(
                final_test_probabilities
            ),
            threshold=(
                selected_threshold
            ),
        )
    )

    trained_at = (
        datetime.now(
            timezone.utc
        ).isoformat()
    )

    model_package = {
        "model": final_model,
        "model_name": (
            selected_result[
                "model_name"
            ]
        ),
        "feature_set": (
            "without_https"
        ),
        "feature_names": (
            selected_feature_names
        ),
        "decision_threshold": float(
            selected_threshold
        ),
        "trained_at": trained_at,
        "analyzer_version": (
            "url-ml-1.0"
        ),
        "final_test_metrics": (
            final_test_metrics
        ),
        "dataset_rows": int(
            len(data)
        ),
        "dataset_domains": int(
            data[
                "registered_domain"
            ].nunique()
        ),
        "random_state": (
            RANDOM_STATE
        ),
    }

    joblib.dump(
        model_package,
        MODEL_PATH,
    )

    metrics_report = {
        "trained_at": trained_at,
        "dataset": {
            "rows": int(
                len(data)
            ),
            "unique_domains": int(
                data[
                    "registered_domain"
                ].nunique()
            ),
            "phishing_share": round(
                float(y.mean()),
                6,
            ),
        },
        "splits": {
            "train_rows": int(
                len(train_indices)
            ),
            "validation_rows": int(
                len(validation_indices)
            ),
            "test_rows": int(
                len(test_indices)
            ),
            "train_domains": int(
                len(train_domains)
            ),
            "validation_domains": int(
                len(validation_domains)
            ),
            "test_domains": int(
                len(test_domains)
            ),
        },
        "candidates": (
            candidate_results
        ),
        "selected_for_deployment": {
            "model_name": (
                selected_result[
                    "model_name"
                ]
            ),
            "feature_set": (
                "without_https"
            ),
            "decision_threshold": round(
                float(
                    selected_threshold
                ),
                6,
            ),
            "final_test_metrics": (
                final_test_metrics
            ),
        },
    }

    METRICS_PATH.write_text(
        json.dumps(
            metrics_report,
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    comparison_rows: list[
        dict[str, object]
    ] = []

    for result in candidate_results:
        comparison_rows.append(
            {
                "model_name": (
                    result["model_name"]
                ),
                "feature_set": (
                    result["feature_set"]
                ),
                "feature_count": (
                    result["feature_count"]
                ),
                "validation_f1": (
                    result["validation"]["f1"]
                ),
                "validation_ap": (
                    result["validation"][
                        "average_precision"
                    ]
                ),
                "test_accuracy": (
                    result["test"][
                        "accuracy"
                    ]
                ),
                "test_precision": (
                    result["test"][
                        "precision"
                    ]
                ),
                "test_recall": (
                    result["test"][
                        "recall"
                    ]
                ),
                "test_f1": (
                    result["test"]["f1"]
                ),
                "test_roc_auc": (
                    result["test"][
                        "roc_auc"
                    ]
                ),
                "test_average_precision": (
                    result["test"][
                        "average_precision"
                    ]
                ),
            }
        )

    pd.DataFrame(
        comparison_rows
    ).to_csv(
        COMPARISON_PATH,
        index=False,
        encoding="utf-8",
    )

    print("\n" + "=" * 70)
    print("ОБУЧЕНИЕ ЗАВЕРШЕНО")
    print("=" * 70)

    print(
        "Выбрана модель:",
        selected_result[
            "model_name"
        ],
    )

    print(
        "Набор признаков:",
        "without_https",
    )

    print(
        "Порог:",
        round(
            selected_threshold,
            6,
        ),
    )

    print(
        "Test F1:",
        final_test_metrics["f1"],
    )

    print(
        "Test Average Precision:",
        final_test_metrics[
            "average_precision"
        ],
    )

    print(
        f"Модель сохранена: "
        f"{MODEL_PATH}"
    )

    print(
        f"Метрики сохранены: "
        f"{METRICS_PATH}"
    )

    print(
        f"Сравнение сохранено: "
        f"{COMPARISON_PATH}"
    )

    print(
        f"Разбиение сохранено: "
        f"{SPLITS_PATH}"
    )


if __name__ == "__main__":
    train_models()