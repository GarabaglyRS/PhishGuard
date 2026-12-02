from __future__ import annotations

import hashlib
import json
import shutil

from pathlib import Path

import joblib


PROJECT_ROOT = (
    Path(__file__)
    .resolve()
    .parents[2]
)

RESULTS_DIR = (
    PROJECT_ROOT
    / "experiments"
    / "results"
)

CANDIDATE_MODEL_PATH = (
    PROJECT_ROOT
    / "experiments"
    / "models"
    / "url"
    / "phishing_url_model_candidate.joblib"
)

PRODUCTION_MODEL_PATH = (
    PROJECT_ROOT
    / "models"
    / "url"
    / "phishing_url_model.joblib"
)

BACKUP_MODEL_PATH = (
    PROJECT_ROOT
    / "models"
    / "url"
    / "phishing_url_model.before_t6.joblib"
)

FREEZE_PATH = (
    RESULTS_DIR
    / "url_final_frozen_configuration.json"
)

FINAL_METRICS_PATH = (
    RESULTS_DIR
    / "url_final_test_metrics.json"
)

APPLIED_REPORT_PATH = (
    RESULTS_DIR
    / "url_frozen_configuration_applied.json"
)


EXPECTED_ML_THRESHOLD = 0.40
EXPECTED_H_WEIGHT = 0.10
EXPECTED_ML_WEIGHT = 0.30
EXPECTED_TI_WEIGHT = 0.60
EXPECTED_SCREENING_THRESHOLD = 25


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


def require_close(
    actual: float,
    expected: float,
    *,
    name: str,
) -> None:

    if abs(
        float(actual)
        - float(expected)
    ) > 1e-9:

        raise RuntimeError(
            f"{name}: ожидалось "
            f"{expected}, получено "
            f"{actual}"
        )


def main() -> None:

    print(
        "=" * 72
    )

    print(
        "APPLY FROZEN URL CONFIGURATION"
    )

    print(
        "=" * 72
    )

    if not FREEZE_PATH.exists():
        raise FileNotFoundError(
            "Не найден freeze-файл: "
            f"{FREEZE_PATH}"
        )

    if not FINAL_METRICS_PATH.exists():
        raise FileNotFoundError(
            "Не найден итоговый T6 report: "
            f"{FINAL_METRICS_PATH}"
        )

    if not CANDIDATE_MODEL_PATH.exists():
        raise FileNotFoundError(
            "Не найдена candidate model: "
            f"{CANDIDATE_MODEL_PATH}"
        )

    freeze = json.loads(
        FREEZE_PATH.read_text(
            encoding="utf-8"
        )
    )

    metrics = json.loads(
        FINAL_METRICS_PATH.read_text(
            encoding="utf-8"
        )
    )

    if not metrics.get(
        "configuration_frozen_before_test"
    ):
        raise RuntimeError(
            "T6 не подтверждает "
            "предварительную фиксацию "
            "конфигурации."
        )

    config = freeze[
        "configuration"
    ]

    require_close(
        config[
            "ml_threshold"
        ],
        EXPECTED_ML_THRESHOLD,
        name="ML threshold",
    )

    require_close(
        config[
            "w_heuristic"
        ],
        EXPECTED_H_WEIGHT,
        name="H weight",
    )

    require_close(
        config[
            "w_ml"
        ],
        EXPECTED_ML_WEIGHT,
        name="ML weight",
    )

    require_close(
        config[
            "w_ti"
        ],
        EXPECTED_TI_WEIGHT,
        name="TI weight",
    )

    if int(
        config[
            "screening_threshold"
        ]
    ) != EXPECTED_SCREENING_THRESHOLD:

        raise RuntimeError(
            "Не совпал screening threshold."
        )

    package = joblib.load(
        CANDIDATE_MODEL_PATH
    )

    if not isinstance(
        package,
        dict,
    ):
        raise RuntimeError(
            "Candidate model package "
            "должен быть словарём."
        )

    if "model" not in package:
        raise RuntimeError(
            "В candidate package "
            "отсутствует model."
        )

    PRODUCTION_MODEL_PATH.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    if (
        PRODUCTION_MODEL_PATH.exists()
        and not BACKUP_MODEL_PATH.exists()
    ):
        shutil.copy2(
            PRODUCTION_MODEL_PATH,
            BACKUP_MODEL_PATH,
        )

        print(
            "Создан backup старой модели:"
        )

        print(
            BACKUP_MODEL_PATH
        )

    final_package = dict(
        package
    )

    final_package[
        "decision_threshold"
    ] = EXPECTED_ML_THRESHOLD

    final_package[
        "analyzer_version"
    ] = "url-ml-final-1.1"

    final_package[
        "configuration_status"
    ] = "frozen_after_validation"

    final_package[
        "selection_note"
    ] = (
        "Selected using validation only; "
        "evaluated once on final test; "
        "no post-final retuning."
    )

    joblib.dump(
        final_package,
        PRODUCTION_MODEL_PATH,
    )

    verification = joblib.load(
        PRODUCTION_MODEL_PATH
    )

    require_close(
        verification[
            "decision_threshold"
        ],
        EXPECTED_ML_THRESHOLD,
        name="saved model threshold",
    )

    report = {
        "status":
            "applied",

        "production_model":
            str(
                PRODUCTION_MODEL_PATH
            ),

        "production_model_sha256":
            sha256_file(
                PRODUCTION_MODEL_PATH
            ),

        "backup_model":
            (
                str(
                    BACKUP_MODEL_PATH
                )
                if BACKUP_MODEL_PATH.exists()
                else None
            ),

        "configuration": {
            "ml_threshold":
                EXPECTED_ML_THRESHOLD,

            "w_heuristic":
                EXPECTED_H_WEIGHT,

            "w_ml":
                EXPECTED_ML_WEIGHT,

            "w_ti":
                EXPECTED_TI_WEIGHT,

            "screening_threshold":
                EXPECTED_SCREENING_THRESHOLD,
        },

        "important":
            (
                "No parameters were selected "
                "or retuned after final test. "
                "This script only applies "
                "the already frozen configuration "
                "to the working project."
            ),
    }

    APPLIED_REPORT_PATH.write_text(
        json.dumps(
            report,
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    print(
        "\nProduction model installed."
    )

    print(
        "ML threshold: 0.40"
    )

    print(
        "Model version: "
        "url-ml-final-1.1"
    )

    print(
        "\nВАЖНО:"
    )

    print(
        "Осталось изменить URL "
        "fusion weights в risk_engine.py."
    )

    print(
        f"\nReport: "
        f"{APPLIED_REPORT_PATH}"
    )


if __name__ == "__main__":
    main()