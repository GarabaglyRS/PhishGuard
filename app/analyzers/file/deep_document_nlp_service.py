from __future__ import annotations

import logging
import time

from typing import Any

from app.analyzers.file.deep_document_schemas import (
    DeepDocumentNlpResult,
    DeepFragmentAnalysisResult,
)
from app.analyzers.file.deep_document_selector import (
    select_deep_document_fragments,
)
from app.analyzers.text.nlp_service import (
    PHISHING_LABEL,
    SAFE_LABEL,
    ensure_output_list,
    get_float_setting,
    get_text_nlp_classifier,
    get_text_nlp_model_name,
    read_boolean_setting,
)
from app.services.deep_document_risk_engine import (
    aggregate_deep_fragment_probabilities,
)
from app.services.text_risk_engine import (
    calculate_nlp_risk_score,
)


logger = logging.getLogger(
    __name__
)


def get_deep_phishing_threshold() -> float:

    return get_float_setting(
        "DEEP_DOCUMENT_NLP_PHISHING_THRESHOLD",
        default=0.60,
    )


def get_deep_strong_fragment_threshold() -> float:

    return get_float_setting(
        "DEEP_DOCUMENT_NLP_STRONG_THRESHOLD",
        default=0.80,
    )


def extract_phishing_probability(
    output: dict[
        str,
        Any,
    ],
) -> float:

    labels = output.get(
        "labels",
        [],
    )

    scores = output.get(
        "scores",
        [],
    )

    mapping = dict(
        zip(
            labels,
            scores,
        )
    )

    return float(
        mapping.get(
            PHISHING_LABEL,
            0.0,
        )
    )


def analyze_document_with_deep_nlp(
    text: str,
) -> DeepDocumentNlpResult:
    """
    Deep Document NLP:

    текст документа
    ->
    selector
    ->
    несколько информативных фрагментов
    ->
    общая mDeBERTa runtime
    ->
    fragment scores
    ->
    robust document aggregation.

    Исходный текст и тексты фрагментов
    в result не сохраняются.
    """

    if not read_boolean_setting(
        "DEEP_DOCUMENT_NLP_ENABLED",
        default=False,
    ):
        return DeepDocumentNlpResult(
            status="disabled",

            model_name=None,

            phishing_probability=None,

            phishing_probability_percent=None,

            strongest_fragment_probability=None,

            strongest_fragment_probability_percent=None,

            phishing_threshold=None,

            strong_fragment_threshold=None,

            risk_score=None,

            decision=None,

            predicted_phishing=None,

            supporting_fragment_count=0,

            strong_fragment_count=0,

            uncertain_fragment_count=0,

            aggregation_method=None,

            original_text_length=len(
                text
                or ""
            ),

            candidate_fragment_count=0,

            selected_fragment_count=0,

            selection_limited=False,

            fragments=[],

            inference_seconds=0.0,

            message=(
                "Deep Document NLP отключён "
                "в настройках приложения."
            ),
        )

    selection = (
        select_deep_document_fragments(
            text
        )
    )

    phishing_threshold = (
        get_deep_phishing_threshold()
    )

    strong_fragment_threshold = (
        get_deep_strong_fragment_threshold()
    )

    if not selection.fragments:
        return DeepDocumentNlpResult(
            status="empty",

            model_name=(
                get_text_nlp_model_name()
            ),

            phishing_probability=None,

            phishing_probability_percent=None,

            strongest_fragment_probability=None,

            strongest_fragment_probability_percent=None,

            phishing_threshold=(
                phishing_threshold
            ),

            strong_fragment_threshold=(
                strong_fragment_threshold
            ),

            risk_score=None,

            decision=None,

            predicted_phishing=None,

            supporting_fragment_count=0,

            strong_fragment_count=0,

            uncertain_fragment_count=0,

            aggregation_method=None,

            original_text_length=(
                selection
                .original_text_length
            ),

            candidate_fragment_count=(
                selection
                .candidate_count
            ),

            selected_fragment_count=0,

            selection_limited=(
                selection
                .selection_limited
            ),

            fragments=[],

            inference_seconds=0.0,

            message=(
                "Для Deep NLP не найден "
                "извлекаемый текст."
            ),
        )

    classifier = (
        get_text_nlp_classifier()
    )

    if classifier is None:
        return DeepDocumentNlpResult(
            status="unavailable",

            model_name=(
                get_text_nlp_model_name()
            ),

            phishing_probability=None,

            phishing_probability_percent=None,

            strongest_fragment_probability=None,

            strongest_fragment_probability_percent=None,

            phishing_threshold=(
                phishing_threshold
            ),

            strong_fragment_threshold=(
                strong_fragment_threshold
            ),

            risk_score=None,

            decision=None,

            predicted_phishing=None,

            supporting_fragment_count=0,

            strong_fragment_count=0,

            uncertain_fragment_count=0,

            aggregation_method=None,

            original_text_length=(
                selection
                .original_text_length
            ),

            candidate_fragment_count=(
                selection
                .candidate_count
            ),

            selected_fragment_count=len(
                selection.fragments
            ),

            selection_limited=(
                selection
                .selection_limited
            ),

            fragments=[],

            inference_seconds=0.0,

            message=(
                "mDeBERTa временно недоступна. "
                "Ошибка Deep NLP не "
                "интерпретируется как "
                "безопасный результат."
            ),
        )

    model_name = (
        get_text_nlp_model_name()
    )

    fragment_texts = [
        fragment.text
        for fragment
        in selection.fragments
    ]

    started = (
        time.perf_counter()
    )

    try:
        raw_outputs = classifier(
            fragment_texts,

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

        outputs = (
            ensure_output_list(
                raw_outputs
            )
        )

        if (
            len(
                outputs
            )
            != len(
                selection.fragments
            )
        ):
            raise ValueError(
                "NLP pipeline вернул "
                "неожиданное количество "
                "результатов."
            )

        fragment_results: list[
            DeepFragmentAnalysisResult
        ] = []

        probabilities: list[
            float
        ] = []

        for fragment, output in zip(
            selection.fragments,
            outputs,
        ):
            probability = (
                extract_phishing_probability(
                    output
                )
            )

            probability = max(
                0.0,
                min(
                    probability,
                    1.0,
                ),
            )

            probabilities.append(
                probability
            )

            fragment_risk_score = (
                calculate_nlp_risk_score(
                    phishing_probability=(
                        probability
                    ),

                    threshold=(
                        phishing_threshold
                    ),
                )
            )

            fragment_results.append(
                DeepFragmentAnalysisResult(
                    position_label=(
                        fragment
                        .position_label
                    ),

                    source=(
                        fragment
                        .source
                    ),

                    start=(
                        fragment
                        .start
                    ),

                    end=(
                        fragment
                        .end
                    ),

                    phishing_probability=(
                        probability
                    ),

                    phishing_probability_percent=round(
                        probability
                        * 100,
                        2,
                    ),

                    risk_score=(
                        fragment_risk_score
                    ),

                    predicted_phishing=(
                        probability
                        >= phishing_threshold
                    ),
                )
            )

        aggregation = (
            aggregate_deep_fragment_probabilities(
                probabilities,

                phishing_threshold=(
                    phishing_threshold
                ),

                strong_fragment_threshold=(
                    strong_fragment_threshold
                ),
            )
        )

        inference_seconds = (
            time.perf_counter()
            - started
        )

        logger.info(
            (
                "Deep Document NLP completed: "
                "model=%s "
                "fragments=%d "
                "candidates=%d "
                "limited=%s "
                "document_probability=%.4f "
                "strongest_probability=%.4f "
                "supporting=%d "
                "strong=%d "
                "decision=%s "
                "risk=%d "
                "time=%.2fs"
            ),
            model_name,
            len(
                fragment_results
            ),
            selection.candidate_count,
            selection.selection_limited,
            aggregation.document_probability,
            aggregation.strongest_probability,
            aggregation.supporting_fragment_count,
            aggregation.strong_fragment_count,
            aggregation.decision,
            aggregation.risk_score,
            inference_seconds,
        )

        return DeepDocumentNlpResult(
            status="available",

            model_name=model_name,

            phishing_probability=(
                aggregation
                .document_probability
            ),

            phishing_probability_percent=round(
                aggregation
                .document_probability
                * 100,
                2,
            ),

            strongest_fragment_probability=(
                aggregation
                .strongest_probability
            ),

            strongest_fragment_probability_percent=round(
                aggregation
                .strongest_probability
                * 100,
                2,
            ),

            phishing_threshold=(
                phishing_threshold
            ),

            strong_fragment_threshold=(
                strong_fragment_threshold
            ),

            risk_score=(
                aggregation
                .risk_score
            ),

            decision=(
                aggregation
                .decision
            ),

            predicted_phishing=(
                aggregation
                .predicted_phishing
            ),

            supporting_fragment_count=(
                aggregation
                .supporting_fragment_count
            ),

            strong_fragment_count=(
                aggregation
                .strong_fragment_count
            ),

            uncertain_fragment_count=(
                aggregation
                .uncertain_fragment_count
            ),

            aggregation_method=(
                aggregation
                .aggregation_method
            ),

            original_text_length=(
                selection
                .original_text_length
            ),

            candidate_fragment_count=(
                selection
                .candidate_count
            ),

            selected_fragment_count=len(
                fragment_results
            ),

            selection_limited=(
                selection
                .selection_limited
            ),

            fragments=(
                fragment_results
            ),

            inference_seconds=(
                inference_seconds
            ),

            message=(
                "Deep NLP на основе mDeBERTa "
                "выполнен по выбранным "
                "информативным фрагментам "
                "с устойчивой document-level "
                "агрегацией."
            ),
        )

    except Exception:
        inference_seconds = (
            time.perf_counter()
            - started
        )

        logger.exception(
            "Ошибка Deep Document NLP inference."
        )

        return DeepDocumentNlpResult(
            status="unavailable",

            model_name=model_name,

            phishing_probability=None,

            phishing_probability_percent=None,

            strongest_fragment_probability=None,

            strongest_fragment_probability_percent=None,

            phishing_threshold=(
                phishing_threshold
            ),

            strong_fragment_threshold=(
                strong_fragment_threshold
            ),

            risk_score=None,

            decision=None,

            predicted_phishing=None,

            supporting_fragment_count=0,

            strong_fragment_count=0,

            uncertain_fragment_count=0,

            aggregation_method=None,

            original_text_length=(
                selection
                .original_text_length
            ),

            candidate_fragment_count=(
                selection
                .candidate_count
            ),

            selected_fragment_count=len(
                selection.fragments
            ),

            selection_limited=(
                selection
                .selection_limited
            ),

            fragments=[],

            inference_seconds=(
                inference_seconds
            ),

            message=(
                "При выполнении Deep NLP "
                "произошла ошибка. Она не "
                "интерпретируется как "
                "безопасный результат."
            ),
        )