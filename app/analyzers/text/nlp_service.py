from __future__ import annotations

import logging
import os

from pathlib import Path
from typing import Any

from dotenv import load_dotenv

from app.analyzers.text.schemas import (
    NlpCategoryResult,
    TextNlpAnalysisResult,
)
from app.services.text_risk_engine import (
    calculate_nlp_risk_score,
)


logger = logging.getLogger(
    __name__
)


PROJECT_ROOT = (
    Path(__file__)
    .resolve()
    .parents[3]
)


load_dotenv(
    PROJECT_ROOT / ".env"
)


MODEL_CACHE_DIR = (
    PROJECT_ROOT
    / "models"
    / "text"
    / "huggingface"
)


DEFAULT_MODEL_NAME = (
    "MoritzLaurer/"
    "mDeBERTa-v3-base-mnli-xnli"
)


PHISHING_LABEL = (
    "признаки фишинга и социальной инженерии"
)

SAFE_LABEL = (
    "обычное безопасное деловое содержание"
)


CATEGORY_LABELS = {
    "urgency": (
        "искусственную срочность "
        "и давление временем"
    ),

    "threat": (
        "угрозу блокировкой, наказанием "
        "или негативными последствиями"
    ),

    "authority": (
        "давление авторитетом руководителя, "
        "банка или службы безопасности"
    ),

    "secrecy": (
        "требование скрыть запрос "
        "от коллег или руководства"
    ),

    "credentials": (
        "запрос пароля, одноразового кода "
        "или конфиденциальных данных"
    ),

    "financial": (
        "требование перевести деньги "
        "или выполнить необычный платёж"
    ),

    "reward": (
        "обещание выигрыша, подарка "
        "или неожиданного вознаграждения"
    ),

    "action": (
        "призыв открыть ссылку, вложение "
        "или установить программу"
    ),
}


_CLASSIFIER: Any | None = None

_MODEL_LOAD_ATTEMPTED = False

_MODEL_LOAD_ERROR: str | None = None


def read_boolean_setting(
    name: str,
    *,
    default: bool,
) -> bool:
    """
    Читает логическую настройку
    из переменных окружения.
    """

    raw_value = os.getenv(
        name
    )

    if raw_value is None:
        return default

    return (
        raw_value
        .strip()
        .lower()
        in {
            "true",
            "1",
            "yes",
            "on",
        }
    )


def get_float_setting(
    name: str,
    *,
    default: float,
) -> float:
    """
    Читает числовую настройку
    из переменных окружения.
    """

    raw_value = os.getenv(
        name,
        str(default),
    )

    try:
        return float(
            raw_value
        )

    except ValueError:
        return default


def get_text_nlp_model_name() -> str:
    """
    Возвращает фактическое имя модели
    обычного Text NLP.

    Deep Document NLP использует
    эту же mDeBERTa-модель.
    """

    return os.getenv(
        "TEXT_NLP_MODEL",
        DEFAULT_MODEL_NAME,
    ).strip()


def get_text_nlp_load_error() -> str | None:
    """
    Возвращает безопасное диагностическое
    сообщение последней ошибки загрузки.
    """

    return _MODEL_LOAD_ERROR


def reset_text_nlp_service() -> None:
    """
    Сбрасывает загруженную модель.

    Используется в автоматических тестах.
    """

    global _CLASSIFIER
    global _MODEL_LOAD_ATTEMPTED
    global _MODEL_LOAD_ERROR

    _CLASSIFIER = None

    _MODEL_LOAD_ATTEMPTED = False

    _MODEL_LOAD_ERROR = None


def initialize_text_nlp_service() -> bool:
    """
    Загружает multilingual NLP-модель
    один раз за время жизни приложения.

    Модель сохраняется локально
    в папке models/text/huggingface.
    """

    global _CLASSIFIER
    global _MODEL_LOAD_ATTEMPTED
    global _MODEL_LOAD_ERROR

    if not read_boolean_setting(
        "TEXT_NLP_ENABLED",
        default=False,
    ):
        return False

    if _MODEL_LOAD_ATTEMPTED:
        return (
            _CLASSIFIER is not None
        )

    _MODEL_LOAD_ATTEMPTED = True

    MODEL_CACHE_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    model_name = (
        get_text_nlp_model_name()
    )

    try:
        import torch

        from transformers import (
            AutoModelForSequenceClassification,
            AutoTokenizer,
            pipeline,
        )

        logger.info(
            "Загрузка Text NLP-модели: %s",
            model_name,
        )

        tokenizer = (
            AutoTokenizer.from_pretrained(
                model_name,
                cache_dir=str(
                    MODEL_CACHE_DIR
                ),
            )
        )

        model = (
            AutoModelForSequenceClassification
            .from_pretrained(
                model_name,
                cache_dir=str(
                    MODEL_CACHE_DIR
                ),
            )
        )

        device = (
            0
            if torch.cuda.is_available()
            else -1
        )

        _CLASSIFIER = pipeline(
            "zero-shot-classification",
            model=model,
            tokenizer=tokenizer,
            device=device,
        )

        _MODEL_LOAD_ERROR = None

        logger.info(
            "Text NLP-модель загружена."
        )

        return True

    except Exception as error:
        _CLASSIFIER = None

        _MODEL_LOAD_ERROR = (
            f"{type(error).__name__}: "
            f"{error}"
        )

        logger.exception(
            "Не удалось загрузить "
            "Text NLP-модель."
        )

        return False


def get_text_nlp_classifier() -> Any | None:
    """
    Возвращает общий zero-shot classifier.

    ВАЖНО:
    функция добавлена для Deep Document NLP.

    Deep НЕ загружает вторую копию
    mDeBERTa в память.

    Обычный Text Analyzer и Deep
    используют один runtime модели.
    """

    if _CLASSIFIER is not None:
        return _CLASSIFIER

    if not initialize_text_nlp_service():
        return None

    return _CLASSIFIER


def split_text_for_nlp(
    text: str,
) -> tuple[
    list[str],
    bool,
]:
    """
    Ограничивает объём текста,
    который передаётся NLP-модели.

    Максимум:
    4 фрагмента примерно по 1400 символов.
    """

    chunk_size = 1400

    max_chunks = 4

    maximum_length = (
        chunk_size
        * max_chunks
    )

    text_truncated = (
        len(text)
        > maximum_length
    )

    prepared_text = text[
        :maximum_length
    ]

    chunks = [
        prepared_text[
            start:
            start + chunk_size
        ]
        for start in range(
            0,
            len(prepared_text),
            chunk_size,
        )
    ]

    return (
        chunks
        or [prepared_text],
        text_truncated,
    )


def ensure_output_list(
    output: Any,
) -> list[
    dict[str, Any]
]:
    """
    Hugging Face pipeline возвращает:

    dict — для одного текста;
    list — для нескольких текстов.

    Функция приводит результат
    к единому виду.
    """

    if isinstance(
        output,
        dict,
    ):
        return [
            output
        ]

    return list(
        output
    )


def analyze_text_with_nlp(
    text: str,
) -> TextNlpAnalysisResult:
    """
    Выполняет zero-shot NLP-анализ текста.

    Используются два вида анализа:

    1. Общая оценка:
       признаки фишинга
       против безопасного содержания.

    2. Семантические категории:
       срочность, угрозы, авторитет,
       секретность, credentials,
       финансы, награда и действие.
    """

    if not read_boolean_setting(
        "TEXT_NLP_ENABLED",
        default=False,
    ):
        return TextNlpAnalysisResult(
            status="disabled",

            model_name=None,

            phishing_probability=None,

            phishing_probability_percent=None,

            phishing_threshold=None,

            risk_score=None,

            predicted_phishing=None,

            categories=[],

            text_truncated=False,

            message=(
                "NLP-анализ отключён "
                "в настройках приложения."
            ),
        )

    classifier = (
        get_text_nlp_classifier()
    )

    if classifier is None:
        return TextNlpAnalysisResult(
            status="unavailable",

            model_name=None,

            phishing_probability=None,

            phishing_probability_percent=None,

            phishing_threshold=None,

            risk_score=None,

            predicted_phishing=None,

            categories=[],

            text_truncated=False,

            message=(
                "NLP-модель временно недоступна. "
                "Результат рассчитан по другим "
                "доступным методам."
            ),
        )

    model_name = (
        get_text_nlp_model_name()
    )

    phishing_threshold = (
        get_float_setting(
            "TEXT_NLP_PHISHING_THRESHOLD",
            default=0.60,
        )
    )

    category_threshold = (
        get_float_setting(
            "TEXT_NLP_CATEGORY_THRESHOLD",
            default=0.55,
        )
    )

    chunks, text_truncated = (
        split_text_for_nlp(
            text
        )
    )

    try:
        # =====================================================
        # 1. ОБЩИЙ КЛАСС «ФИШИНГ / БЕЗОПАСНО»
        # =====================================================

        phishing_outputs = (
            classifier(
                chunks,

                candidate_labels=[
                    PHISHING_LABEL,
                    SAFE_LABEL,
                ],

                multi_label=False,

                hypothesis_template=(
                    "Это сообщение содержит {}."
                ),
            )
        )

        phishing_results = (
            ensure_output_list(
                phishing_outputs
            )
        )

        phishing_probability = 0.0

        for output in phishing_results:
            labels = output[
                "labels"
            ]

            scores = output[
                "scores"
            ]

            score_mapping = dict(
                zip(
                    labels,
                    scores,
                )
            )

            chunk_phishing_score = float(
                score_mapping.get(
                    PHISHING_LABEL,
                    0.0,
                )
            )

            phishing_probability = max(
                phishing_probability,
                chunk_phishing_score,
            )

        # =====================================================
        # 2. СМЫСЛОВЫЕ КАТЕГОРИИ
        # =====================================================

        category_outputs = (
            classifier(
                chunks,

                candidate_labels=list(
                    CATEGORY_LABELS.values()
                ),

                multi_label=True,

                hypothesis_template=(
                    "Это сообщение содержит {}."
                ),
            )
        )

        category_results_raw = (
            ensure_output_list(
                category_outputs
            )
        )

        category_max_scores = {
            code: 0.0
            for code
            in CATEGORY_LABELS
        }

        reverse_category_labels = {
            label: code
            for code, label
            in CATEGORY_LABELS.items()
        }

        for output in category_results_raw:
            labels = output[
                "labels"
            ]

            scores = output[
                "scores"
            ]

            for label, score in zip(
                labels,
                scores,
            ):
                code = (
                    reverse_category_labels
                    .get(
                        label
                    )
                )

                if code is None:
                    continue

                category_max_scores[
                    code
                ] = max(
                    category_max_scores[
                        code
                    ],
                    float(
                        score
                    ),
                )

        categories = [
            NlpCategoryResult(
                code=code,

                label=(
                    CATEGORY_LABELS[
                        code
                    ]
                ),

                score=score,

                score_percent=round(
                    score * 100,
                    2,
                ),

                detected=(
                    score
                    >= category_threshold
                ),
            )
            for code, score
            in category_max_scores.items()
        ]

        categories.sort(
            key=lambda item: (
                item.score
            ),
            reverse=True,
        )

        # =====================================================
        # 3. РАСЧЁТ NLP-РИСКА
        # =====================================================

        # Семантические категории используются
        # как объяснение результата.
        #
        # Они НЕ должны самостоятельно
        # определять итоговый NLP-риск:
        # generic zero-shot модель может
        # высоко оценивать технические,
        # маркетинговые и деловые сообщения.

        risk_score = (
            calculate_nlp_risk_score(
                phishing_probability=(
                    phishing_probability
                ),
                threshold=(
                    phishing_threshold
                ),
            )
        )

        # =====================================================
        # 4. РЕЗУЛЬТАТ
        # =====================================================

        return TextNlpAnalysisResult(
            status="available",

            model_name=model_name,

            phishing_probability=(
                phishing_probability
            ),

            phishing_probability_percent=round(
                phishing_probability
                * 100,
                2,
            ),

            phishing_threshold=(
                phishing_threshold
            ),

            risk_score=(
                risk_score
            ),

            predicted_phishing=(
                phishing_probability
                >= phishing_threshold
            ),

            categories=(
                categories
            ),

            text_truncated=(
                text_truncated
            ),

            message=(
                "Zero-shot NLP-анализ "
                "выполнен успешно."
            ),
        )

    except Exception:
        logger.exception(
            "Ошибка Text NLP inference."
        )

        return TextNlpAnalysisResult(
            status="unavailable",

            model_name=model_name,

            phishing_probability=None,

            phishing_probability_percent=None,

            phishing_threshold=(
                phishing_threshold
            ),

            risk_score=None,

            predicted_phishing=None,

            categories=[],

            text_truncated=(
                text_truncated
            ),

            message=(
                "При выполнении NLP-анализа "
                "произошла ошибка. Она не "
                "интерпретируется как "
                "безопасный результат."
            ),
        )