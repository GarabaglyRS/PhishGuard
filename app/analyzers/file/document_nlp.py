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
    PROJECT_ROOT
    / ".env"
)


MODEL_CACHE_DIR = (
    PROJECT_ROOT
    / "models"
    / "document"
    / "huggingface"
)


DEFAULT_DOCUMENT_MODEL_NAME = (
    "MoritzLaurer/"
    "multilingual-MiniLMv2-L6-mnli-xnli"
)


PHISHING_LABEL = (
    "признаки фишинга "
    "и социальной инженерии"
)


SAFE_LABEL = (
    "обычное безопасное "
    "деловое содержание"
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


_DOCUMENT_CLASSIFIER: Any | None = None

_DOCUMENT_MODEL_LOAD_ATTEMPTED = False

_DOCUMENT_MODEL_LOAD_ERROR: str | None = None


def read_boolean_setting(
    name: str,
    *,
    default: bool,
) -> bool:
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


def get_document_nlp_model_name() -> str:
    """
    Возвращает модель только
    Document NLP.

    TEXT_NLP_MODEL здесь
    принципиально не используется.
    """

    return os.getenv(
        "DOCUMENT_NLP_MODEL",
        DEFAULT_DOCUMENT_MODEL_NAME,
    ).strip()


def reset_document_nlp_service() -> None:
    """
    Используется тестами.

    Не затрагивает Text NLP service.
    """

    global _DOCUMENT_CLASSIFIER
    global _DOCUMENT_MODEL_LOAD_ATTEMPTED
    global _DOCUMENT_MODEL_LOAD_ERROR

    _DOCUMENT_CLASSIFIER = None

    _DOCUMENT_MODEL_LOAD_ATTEMPTED = (
        False
    )

    _DOCUMENT_MODEL_LOAD_ERROR = None


def initialize_document_nlp_service() -> bool:
    """
    Загружает MiniLM для документов
    один раз за жизнь процесса.

    Этот cache полностью отделён
    от Text Analyzer / mDeBERTa.
    """

    global _DOCUMENT_CLASSIFIER
    global _DOCUMENT_MODEL_LOAD_ATTEMPTED
    global _DOCUMENT_MODEL_LOAD_ERROR

    if not read_boolean_setting(
        "DOCUMENT_NLP_ENABLED",
        default=False,
    ):
        return False

    if _DOCUMENT_MODEL_LOAD_ATTEMPTED:
        return (
            _DOCUMENT_CLASSIFIER
            is not None
        )

    _DOCUMENT_MODEL_LOAD_ATTEMPTED = (
        True
    )

    MODEL_CACHE_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    model_name = (
        get_document_nlp_model_name()
    )

    try:
        import torch

        from transformers import (
            AutoModelForSequenceClassification,
            AutoTokenizer,
            pipeline,
        )

        logger.info(
            "Загрузка Document NLP-модели: %s",
            model_name,
        )

        tokenizer = (
            AutoTokenizer
            .from_pretrained(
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

        _DOCUMENT_CLASSIFIER = pipeline(
            "zero-shot-classification",
            model=model,
            tokenizer=tokenizer,
            device=device,
        )

        _DOCUMENT_MODEL_LOAD_ERROR = (
            None
        )

        logger.info(
            "Document NLP-модель "
            "успешно загружена."
        )

        return True

    except Exception as error:
        _DOCUMENT_CLASSIFIER = None

        _DOCUMENT_MODEL_LOAD_ERROR = (
            f"{type(error).__name__}: "
            f"{error}"
        )

        logger.exception(
            "Не удалось загрузить "
            "Document NLP-модель."
        )

        return False


def normalize_document_text(
    text: str,
) -> str:
    """
    Убирает избыточные пробелы,
    сохраняя смысл документа.
    """

    return " ".join(
        text.split()
    )


def select_representative_fragments(
    text: str,
    *,
    fragment_size: int = 1200,
    max_fragments: int = 3,
) -> tuple[
    list[str],
    bool,
]:
    """
    Для длинного документа выбираются:

    - начало;
    - середина;
    - конец.

    Это общий механизм для PDF,
    будущих DOCX и XLSX.
    """

    prepared = normalize_document_text(
        text
    )

    if not prepared:
        return (
            [""],
            False,
        )

    maximum_direct_length = (
        fragment_size
        * max_fragments
    )

    if (
        len(prepared)
        <= maximum_direct_length
    ):
        fragments = [
            prepared[
                start:
                start + fragment_size
            ]
            for start
            in range(
                0,
                len(prepared),
                fragment_size,
            )
        ]

        return (
            fragments
            or [prepared],
            False,
        )

    first = prepared[
        :fragment_size
    ]

    middle_start = max(
        0,
        (
            len(prepared)
            // 2
        )
        - (
            fragment_size
            // 2
        ),
    )

    middle = prepared[
        middle_start:
        middle_start
        + fragment_size
    ]

    last = prepared[
        -fragment_size:
    ]

    fragments: list[str] = []

    for fragment in (
        first,
        middle,
        last,
    ):
        if (
            fragment
            and fragment
            not in fragments
        ):
            fragments.append(
                fragment
            )

    return (
        fragments,
        True,
    )


def ensure_output_list(
    output: Any,
) -> list[
    dict[str, Any]
]:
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


def analyze_document_text_with_nlp(
    text: str,
) -> TextNlpAnalysisResult:
    """
    FAST NLP документов.

    ВАЖНО:
    - использует DOCUMENT_NLP_MODEL;
    - не использует TEXT_NLP_MODEL;
    - phishing-class определяет NLP risk;
    - categories только объясняют результат.
    """

    if not read_boolean_setting(
        "DOCUMENT_NLP_ENABLED",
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
                "Document NLP-анализ "
                "отключён."
            ),
        )

    if (
        _DOCUMENT_CLASSIFIER
        is None
        and not (
            initialize_document_nlp_service()
        )
    ):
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
                "Document NLP-модель "
                "временно недоступна. "
                "Другие компоненты анализа "
                "продолжают учитываться."
            ),
        )

    assert (
        _DOCUMENT_CLASSIFIER
        is not None
    )

    model_name = (
        get_document_nlp_model_name()
    )

    phishing_threshold = (
        get_float_setting(
            "DOCUMENT_NLP_PHISHING_THRESHOLD",
            default=0.60,
        )
    )

    category_threshold = (
        get_float_setting(
            "DOCUMENT_NLP_CATEGORY_THRESHOLD",
            default=0.55,
        )
    )

    (
        fragments,
        text_truncated,
    ) = (
        select_representative_fragments(
            text
        )
    )

    try:
        phishing_outputs = (
            _DOCUMENT_CLASSIFIER(
                fragments,
                candidate_labels=[
                    PHISHING_LABEL,
                    SAFE_LABEL,
                ],
                multi_label=False,
                hypothesis_template=(
                    "Этот фрагмент документа "
                    "содержит {}."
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
            score_mapping = dict(
                zip(
                    output["labels"],
                    output["scores"],
                )
            )

            phishing_probability = max(
                phishing_probability,
                float(
                    score_mapping.get(
                        PHISHING_LABEL,
                        0.0,
                    )
                ),
            )

        category_outputs = (
            _DOCUMENT_CLASSIFIER(
                fragments,
                candidate_labels=list(
                    CATEGORY_LABELS.values()
                ),
                multi_label=True,
                hypothesis_template=(
                    "Этот фрагмент документа "
                    "содержит {}."
                ),
            )
        )

        raw_category_results = (
            ensure_output_list(
                category_outputs
            )
        )

        reverse_category_labels = {
            label: code
            for code, label
            in CATEGORY_LABELS.items()
        }

        category_max_scores = {
            code: 0.0
            for code
            in CATEGORY_LABELS
        }

        for output in raw_category_results:
            for label, score in zip(
                output["labels"],
                output["scores"],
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
                    float(score),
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
                    score
                    * 100,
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
            key=lambda item: item.score,
            reverse=True,
        )

        # КЛЮЧЕВО:
        # категории НЕ повышают risk_score
        # самостоятельно.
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
            risk_score=risk_score,
            predicted_phishing=(
                phishing_probability
                >= phishing_threshold
            ),
            categories=categories,
            text_truncated=(
                text_truncated
            ),
            message=(
                "Быстрый Document NLP-анализ "
                "MiniLM выполнен успешно."
            ),
        )

    except Exception as error:
        logger.exception(
            "Ошибка Document NLP inference."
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
                "Document NLP завершился "
                "ошибкой. Это не "
                "интерпретируется как "
                "безопасный результат."
            ),
        )