from __future__ import annotations

import logging

from pathlib import Path
from typing import Any

import joblib
import pandas as pd

from app.analyzers.url.ml_features import (
    extract_ml_features,
)
from app.analyzers.url.schemas import (
    MlAnalysisResult,
    NormalizedUrl,
)


logger = logging.getLogger(
    __name__
)


PROJECT_ROOT = Path(__file__).resolve().parents[3]

MODEL_PATH = (
    PROJECT_ROOT
    / "models"
    / "url"
    / "phishing_url_model.joblib"
)


_MODEL_PACKAGE: dict[str, Any] | None = None
_MODEL_LOAD_ATTEMPTED = False
_MODEL_LOAD_ERROR: str | None = None


REQUIRED_PACKAGE_KEYS = {
    "model",
    "model_name",
    "feature_names",
    "decision_threshold",
    "feature_set",
    "analyzer_version",
}


def initialize_url_ml_service() -> bool:
    """
    Загружает модель один раз.

    Ошибка загрузки не останавливает FastAPI:
    URL продолжит анализироваться эвристиками,
    а ML-статус будет обозначен как unavailable.
    """

    global _MODEL_PACKAGE
    global _MODEL_LOAD_ATTEMPTED
    global _MODEL_LOAD_ERROR

    if _MODEL_LOAD_ATTEMPTED:
        return _MODEL_PACKAGE is not None

    _MODEL_LOAD_ATTEMPTED = True

    if not MODEL_PATH.exists():
        _MODEL_LOAD_ERROR = (
            f"Файл модели не найден: "
            f"{MODEL_PATH}"
        )

        logger.warning(
            _MODEL_LOAD_ERROR
        )

        return False

    try:
        package = joblib.load(
            MODEL_PATH
        )

        if not isinstance(
            package,
            dict,
        ):
            raise ValueError(
                "Пакет модели должен быть словарём."
            )

        missing_keys = (
            REQUIRED_PACKAGE_KEYS
            - set(package)
        )

        if missing_keys:
            raise ValueError(
                "В пакете модели отсутствуют поля: "
                + ", ".join(
                    sorted(missing_keys)
                )
            )

        model = package["model"]

        if not hasattr(
            model,
            "predict_proba",
        ):
            raise ValueError(
                "Модель не поддерживает predict_proba."
            )

        feature_names = package[
            "feature_names"
        ]

        if not isinstance(
            feature_names,
            list,
        ) or not feature_names:
            raise ValueError(
                "Список ML-признаков отсутствует "
                "или имеет неверный формат."
            )

        _MODEL_PACKAGE = package
        _MODEL_LOAD_ERROR = None

        logger.info(
            "URL ML-модель загружена: %s",
            package["model_name"],
        )

        return True

    except Exception as error:
        _MODEL_PACKAGE = None

        _MODEL_LOAD_ERROR = (
            f"{type(error).__name__}: "
            f"{error}"
        )

        logger.exception(
            "Не удалось загрузить URL ML-модель."
        )

        return False


def get_url_ml_service_status() -> dict[str, object]:
    """
    Возвращает техническое состояние модели.
    """

    if not _MODEL_LOAD_ATTEMPTED:
        initialize_url_ml_service()

    if _MODEL_PACKAGE is None:
        return {
            "available": False,
            "model_path": str(
                MODEL_PATH
            ),
            "error": _MODEL_LOAD_ERROR,
        }

    return {
        "available": True,
        "model_path": str(
            MODEL_PATH
        ),
        "model_name": (
            _MODEL_PACKAGE[
                "model_name"
            ]
        ),
        "feature_set": (
            _MODEL_PACKAGE[
                "feature_set"
            ]
        ),
        "analyzer_version": (
            _MODEL_PACKAGE[
                "analyzer_version"
            ]
        ),
    }


def analyze_url_with_ml(
    normalized_url: NormalizedUrl,
) -> MlAnalysisResult:
    """
    Выполняет ML-анализ одного URL.

    Ошибка модели возвращается как unavailable,
    а не как нулевая вероятность фишинга.
    """

    if not _MODEL_LOAD_ATTEMPTED:
        initialize_url_ml_service()

    if _MODEL_PACKAGE is None:
        return MlAnalysisResult(
            status="unavailable",
            model_name=None,
            feature_set=None,
            probability=None,
            probability_percent=None,
            threshold=None,
            predicted_phishing=None,
            model_version=None,
            message=(
                "ML-анализ временно недоступен. "
                "Итог построен по остальным "
                "доступным методам."
            ),
        )

    try:
        feature_values = extract_ml_features(
            normalized_url
        )

        feature_names: list[str] = (
            _MODEL_PACKAGE[
                "feature_names"
            ]
        )

        missing_features = [
            feature_name
            for feature_name in feature_names
            if feature_name
            not in feature_values
        ]

        if missing_features:
            raise ValueError(
                "Не удалось сформировать признаки: "
                + ", ".join(
                    missing_features
                )
            )

        feature_frame = pd.DataFrame(
            [
                {
                    feature_name: (
                        feature_values[
                            feature_name
                        ]
                    )
                    for feature_name
                    in feature_names
                }
            ],
            columns=feature_names,
        )

        model = _MODEL_PACKAGE[
            "model"
        ]

        probability = float(
            model.predict_proba(
                feature_frame
            )[0][1]
        )

        threshold = float(
            _MODEL_PACKAGE[
                "decision_threshold"
            ]
        )

        predicted_phishing = (
            probability >= threshold
        )

        return MlAnalysisResult(
            status="available",
            model_name=str(
                _MODEL_PACKAGE[
                    "model_name"
                ]
            ),
            feature_set=str(
                _MODEL_PACKAGE[
                    "feature_set"
                ]
            ),
            probability=probability,
            probability_percent=round(
                probability * 100,
                2,
            ),
            threshold=threshold,
            predicted_phishing=(
                predicted_phishing
            ),
            model_version=str(
                _MODEL_PACKAGE[
                    "analyzer_version"
                ]
            ),
            message=(
                "ML-анализ выполнен успешно."
            ),
        )

    except Exception as error:
        logger.exception(
            "Ошибка ML-анализа URL."
        )

        return MlAnalysisResult(
            status="unavailable",
            model_name=str(
                _MODEL_PACKAGE.get(
                    "model_name",
                    "unknown",
                )
            ),
            feature_set=str(
                _MODEL_PACKAGE.get(
                    "feature_set",
                    "unknown",
                )
            ),
            probability=None,
            probability_percent=None,
            threshold=None,
            predicted_phishing=None,
            model_version=str(
                _MODEL_PACKAGE.get(
                    "analyzer_version",
                    "unknown",
                )
            ),
            message=(
                "ML-модель загружена, но при анализе "
                "произошла ошибка. Результат не был "
                "интерпретирован как безопасный."
            ),
        )