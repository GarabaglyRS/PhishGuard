from __future__ import annotations

import argparse
import asyncio
import csv
import dataclasses
import hashlib
import importlib
import inspect
import json
import math
import platform
import statistics
import sys
import time

from collections import Counter
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any, Mapping


PROJECT_ROOT = Path(
    __file__
).resolve().parents[2]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(
        0,
        str(PROJECT_ROOT),
    )


EXPERIMENT_ROOT = (
    PROJECT_ROOT
    / "experiments"
)

DEFAULT_INPUT_PATH = (
    EXPERIMENT_ROOT
    / "data"
    / "prepared"
    / "url_validation.csv"
)

RESULTS_DIR = (
    EXPERIMENT_ROOT
    / "results"
)


SCREENING_THRESHOLD = 25
HIGH_CONFIDENCE_THRESHOLD = 60


REFERENCE_METRICS = {
    "recall": 0.961,
    "fnr": 0.039,
    "precision": 0.965,
    "fdr": 0.035,
    "f1": 0.963,
}


RESULT_FIELDS = [
    "sample_id",
    "split",
    "true_label",
    "label",
    "source",
    "source_id",
    "registered_domain",
    "url_sha256",
    "status",
    "error_type",
    "error_message",
    "final_score",
    "reported_risk_level",
    "prediction_screening",
    "prediction_high_confidence",
    "heuristic_score",
    "ml_probability",
    "ml_score",
    "ml_threshold",
    "ti_score",
    "trust_adjustment",
    "evidence_codes",
    "elapsed_ms",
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


def sha256_text(
    value: str,
) -> str:
    return hashlib.sha256(
        value.encode(
            "utf-8"
        )
    ).hexdigest()


def load_validation_rows(
    path: Path,
) -> list[dict[str, str]]:
    if not path.exists():
        raise FileNotFoundError(
            "Validation dataset "
            "не найден: "
            f"{path}"
        )

    with path.open(
        "r",
        encoding="utf-8-sig",
        newline="",
    ) as file:
        reader = csv.DictReader(
            file
        )

        required = {
            "sample_id",
            "split",
            "true_label",
            "label",
            "source",
            "url",
            "registered_domain",
            "url_sha256",
        }

        missing = (
            required
            - set(
                reader.fieldnames
                or []
            )
        )

        if missing:
            raise ValueError(
                "Validation CSV "
                "не содержит столбцы: "
                + ", ".join(
                    sorted(
                        missing
                    )
                )
            )

        rows = list(
            reader
        )

    if not rows:
        raise ValueError(
            "Validation dataset пуст."
        )

    wrong_split = [
        row["sample_id"]
        for row in rows
        if (
            str(
                row.get(
                    "split",
                    "",
                )
            )
            .strip()
            != "validation"
        )
    ]

    if wrong_split:
        raise RuntimeError(
            "Этот runner разрешено "
            "использовать только "
            "с validation set. "
            "Обнаружены другие split. "
            "Пример: "
            f"{wrong_split[0]}"
        )

    labels = Counter(
        str(
            row.get(
                "true_label",
                ""
            )
        ).strip()
        for row in rows
    )

    print(
        "Validation label counts: "
        f"{dict(labels)}"
    )

    return rows


def object_to_plain(
    value: Any,
) -> Any:
    if value is None:
        return None

    if isinstance(
        value,
        (
            str,
            int,
            float,
            bool,
        ),
    ):
        return value

    if isinstance(
        value,
        Enum,
    ):
        return value.value

    if isinstance(
        value,
        Path,
    ):
        return str(
            value
        )

    if dataclasses.is_dataclass(
        value
    ):
        return object_to_plain(
            dataclasses.asdict(
                value
            )
        )

    if hasattr(
        value,
        "model_dump",
    ):
        try:
            return object_to_plain(
                value.model_dump()
            )
        except Exception:
            pass

    if hasattr(
        value,
        "dict",
    ):
        try:
            return object_to_plain(
                value.dict()
            )
        except Exception:
            pass

    if isinstance(
        value,
        Mapping,
    ):
        return {
            str(key):
                object_to_plain(
                    item
                )
            for (
                key,
                item,
            )
            in value.items()
        }

    if isinstance(
        value,
        (
            list,
            tuple,
            set,
        ),
    ):
        return [
            object_to_plain(
                item
            )
            for item
            in value
        ]

    if hasattr(
        value,
        "__dict__",
    ):
        try:
            return {
                str(key):
                    object_to_plain(
                        item
                    )
                for (
                    key,
                    item,
                )
                in vars(
                    value
                ).items()
                if not str(
                    key
                ).startswith(
                    "_"
                )
            }
        except Exception:
            pass

    return str(
        value
    )


def direct_value(
    data: Any,
    keys: tuple[str, ...],
) -> Any:
    if not isinstance(
        data,
        dict,
    ):
        return None

    for key in keys:
        if (
            key in data
            and data[
                key
            ]
            is not None
        ):
            return data[
                key
            ]

    for wrapper in (
        "result",
        "analysis",
        "report",
        "risk",
    ):
        child = data.get(
            wrapper
        )

        if isinstance(
            child,
            dict,
        ):
            for key in keys:
                if (
                    key in child
                    and child[
                        key
                    ]
                    is not None
                ):
                    return child[
                        key
                    ]

    return None


def recursive_value(
    data: Any,
    keys: tuple[str, ...],
) -> Any:
    if isinstance(
        data,
        dict,
    ):
        for key in keys:
            if (
                key in data
                and data[
                    key
                ]
                is not None
            ):
                return data[
                    key
                ]

        for value in data.values():
            found = recursive_value(
                value,
                keys,
            )

            if found is not None:
                return found

    elif isinstance(
        data,
        list,
    ):
        for value in data:
            found = recursive_value(
                value,
                keys,
            )

            if found is not None:
                return found

    return None


def as_float(
    value: Any,
) -> float | None:
    if value is None:
        return None

    if isinstance(
        value,
        bool,
    ):
        return float(
            int(
                value
            )
        )

    try:
        result = float(
            value
        )
    except (
        TypeError,
        ValueError,
    ):
        return None

    if not math.isfinite(
        result
    ):
        return None

    return result


def as_text(
    value: Any,
) -> str:
    if value is None:
        return ""

    if isinstance(
        value,
        Enum,
    ):
        return str(
            value.value
        )

    return str(
        value
    )


def extract_final_score(
    data: Any,
) -> float:
    value = direct_value(
        data,
        (
            "final_score",
            "final_risk_score",
            "risk_score",
            "final_risk",
        ),
    )

    if value is None:
        value = recursive_value(
            data,
            (
                "final_score",
                "final_risk_score",
                "risk_score",
                "final_risk",
            ),
        )

    if value is None:
        # Разрешаем обычное score
        # только на верхнем уровне,
        # чтобы случайно не взять
        # score одного evidence.
        value = direct_value(
            data,
            (
                "score",
            ),
        )

    score = as_float(
        value
    )

    if score is None:
        raise RuntimeError(
            "Не удалось извлечь "
            "final URL risk score "
            "из результата анализатора."
        )

    if not (
        0.0
        <= score
        <= 100.0
    ):
        raise RuntimeError(
            "URL Analyzer вернул "
            "risk score вне "
            f"диапазона 0–100: {score}"
        )

    return score


def extract_evidence_codes(
    data: Any,
) -> str:
    evidence = recursive_value(
        data,
        (
            "evidence",
            "evidences",
            "reasons",
        ),
    )

    if not isinstance(
        evidence,
        list,
    ):
        return ""

    codes: list[str] = []

    for item in evidence:
        if not isinstance(
            item,
            dict,
        ):
            continue

        code = (
            item.get(
                "code"
            )
            or item.get(
                "rule_code"
            )
            or item.get(
                "id"
            )
        )

        if code:
            codes.append(
                str(
                    code
                )
            )

    return "|".join(
        sorted(
            set(
                codes
            )
        )
    )


def extract_trust_adjustment(
    data: Any,
) -> float | None:
    value = recursive_value(
        data,
        (
            "applied_adjustment",
            "trust_adjustment",
        ),
    )

    return as_float(
        value
    )


def resolve_analyzer(
):
    module = importlib.import_module(
        "app.analyzers.url.analyzer"
    )

    candidates = (
        "analyze_url",
        "analyze",
        "run_url_analysis",
    )

    for name in candidates:
        function = getattr(
            module,
            name,
            None,
        )

        if callable(
            function
        ):
            return (
                module,
                function,
                name,
            )

    available = [
        name
        for (
            name,
            value,
        )
        in inspect.getmembers(
            module
        )
        if (
            inspect.isfunction(
                value
            )
            and not name.startswith(
                "_"
            )
        )
    ]

    raise RuntimeError(
        "Не найден публичный "
        "URL analyzer callable. "
        "Доступные функции: "
        + ", ".join(
            available
        )
    )


def prepare_call(
    function,
    raw_url: str,
) -> tuple[
    tuple[Any, ...],
    dict[str, Any],
]:
    signature = inspect.signature(
        function
    )

    parameters = list(
        signature
        .parameters
        .values()
    )

    url_parameter_names = (
        "raw_url",
        "url",
        "input_url",
        "url_value",
        "value",
    )

    for name in url_parameter_names:
        parameter = (
            signature
            .parameters
            .get(
                name
            )
        )

        if parameter is None:
            continue

        if (
            parameter.kind
            == inspect.Parameter
            .POSITIONAL_ONLY
        ):
            return (
                (
                    raw_url,
                ),
                {},
            )

        return (
            (),
            {
                name:
                    raw_url,
            },
        )

    required = [
        parameter
        for parameter
        in parameters
        if (
            parameter.default
            is inspect.Parameter.empty

            and parameter.kind
            not in (
                inspect.Parameter
                .VAR_POSITIONAL,

                inspect.Parameter
                .VAR_KEYWORD,
            )
        )
    ]

    if len(
        required
    ) == 1:
        return (
            (
                raw_url,
            ),
            {},
        )

    raise RuntimeError(
        "Не удалось автоматически "
        "определить параметр URL "
        "у функции "
        f"{function.__name__}"
        f"{signature}. "
        "Runner намеренно не "
        "подставляет неизвестные "
        "обязательные зависимости."
    )


def invoke_analyzer(
    function,
    raw_url: str,
):
    args, kwargs = prepare_call(
        function,
        raw_url,
    )

    result = function(
        *args,
        **kwargs,
    )

    if inspect.isawaitable(
        result
    ):
        result = asyncio.run(
            result
        )

    return result


def derive_risk_level(
    score: float,
) -> str:
    if score >= 60:
        return "high"

    if score >= 25:
        return "medium"

    return "low"


def analyze_one(
    row: dict[str, str],
    function,
) -> dict[str, Any]:
    started = time.perf_counter()

    base = {
        "sample_id":
            row.get(
                "sample_id",
                "",
            ),

        "split":
            row.get(
                "split",
                "",
            ),

        "true_label":
            row.get(
                "true_label",
                "",
            ),

        "label":
            row.get(
                "label",
                "",
            ),

        "source":
            row.get(
                "source",
                "",
            ),

        "source_id":
            row.get(
                "source_id",
                "",
            ),

        "registered_domain":
            row.get(
                "registered_domain",
                "",
            ),

        "url_sha256":
            row.get(
                "url_sha256",
                "",
            ),
    }

    try:
        raw_url = str(
            row["url"]
        )

        result = invoke_analyzer(
            function,
            raw_url,
        )

        elapsed_ms = (
            time.perf_counter()
            - started
        ) * 1000.0

        plain = object_to_plain(
            result
        )

        score = extract_final_score(
            plain
        )

        reported_level = (
            direct_value(
                plain,
                (
                    "risk_level",
                    "final_risk_level",
                    "level",
                ),
            )
        )

        heuristic_score = as_float(
            recursive_value(
                plain,
                (
                    "heuristic_score",
                    "heuristics_score",
                ),
            )
        )

        ml_probability = as_float(
            recursive_value(
                plain,
                (
                    "ml_probability",
                    "model_probability",
                    "phishing_probability",
                ),
            )
        )

        ml_score = as_float(
            recursive_value(
                plain,
                (
                    "ml_score",
                    "ml_risk",
                    "ml_risk_score",
                ),
            )
        )

        ml_threshold = as_float(
            recursive_value(
                plain,
                (
                    "ml_threshold",
                    "model_threshold",
                ),
            )
        )

        ti_score = as_float(
            recursive_value(
                plain,
                (
                    "threat_intelligence_score",
                    "ti_score",
                    "reputation_score",
                ),
            )
        )

        return {
            **base,

            "status":
                "completed",

            "error_type":
                "",

            "error_message":
                "",

            "final_score":
                round(
                    score,
                    6,
                ),

            "reported_risk_level":
                (
                    as_text(
                        reported_level
                    )
                    or derive_risk_level(
                        score
                    )
                ),

            "prediction_screening":
                int(
                    score
                    >= SCREENING_THRESHOLD
                ),

            "prediction_high_confidence":
                int(
                    score
                    >= HIGH_CONFIDENCE_THRESHOLD
                ),

            "heuristic_score":
                (
                    ""
                    if heuristic_score
                    is None
                    else round(
                        heuristic_score,
                        6,
                    )
                ),

            "ml_probability":
                (
                    ""
                    if ml_probability
                    is None
                    else round(
                        ml_probability,
                        8,
                    )
                ),

            "ml_score":
                (
                    ""
                    if ml_score
                    is None
                    else round(
                        ml_score,
                        6,
                    )
                ),

            "ml_threshold":
                (
                    ""
                    if ml_threshold
                    is None
                    else round(
                        ml_threshold,
                        8,
                    )
                ),

            "ti_score":
                (
                    ""
                    if ti_score
                    is None
                    else round(
                        ti_score,
                        6,
                    )
                ),

            "trust_adjustment":
                (
                    ""
                    if (
                        adjustment :=
                        extract_trust_adjustment(
                            plain
                        )
                    )
                    is None
                    else round(
                        adjustment,
                        6,
                    )
                ),

            "evidence_codes":
                extract_evidence_codes(
                    plain
                ),

            "elapsed_ms":
                round(
                    elapsed_ms,
                    3,
                ),
        }

    except Exception as error:
        elapsed_ms = (
            time.perf_counter()
            - started
        ) * 1000.0

        return {
            **base,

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

            "final_score":
                "",

            "reported_risk_level":
                "",

            "prediction_screening":
                "",

            "prediction_high_confidence":
                "",

            "heuristic_score":
                "",

            "ml_probability":
                "",

            "ml_score":
                "",

            "ml_threshold":
                "",

            "ti_score":
                "",

            "trust_adjustment":
                "",

            "evidence_codes":
                "",

            "elapsed_ms":
                round(
                    elapsed_ms,
                    3,
                ),
        }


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


def compute_confusion_metrics(
    rows: list[
        dict[str, Any]
    ],
    *,
    prediction_field: str,
) -> dict[str, Any]:
    tp = 0
    tn = 0
    fp = 0
    fn = 0

    for row in rows:
        true_label = int(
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
            true_label == 1
            and prediction == 1
        ):
            tp += 1

        elif (
            true_label == 0
            and prediction == 0
        ):
            tn += 1

        elif (
            true_label == 0
            and prediction == 1
        ):
            fp += 1

        elif (
            true_label == 1
            and prediction == 0
        ):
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
        "tp": tp,
        "tn": tn,
        "fp": fp,
        "fn": fn,
        "recall": recall,
        "fnr": fnr,
        "precision": precision,
        "fdr": fdr,
        "fpr": fpr,
        "specificity": specificity,
        "accuracy": accuracy,
        "f1": f1,
    }


def percentile_nearest_rank(
    values: list[float],
    percentile: float,
) -> float | None:
    if not values:
        return None

    ordered = sorted(
        values
    )

    rank = max(
        1,
        math.ceil(
            percentile
            * len(
                ordered
            )
        ),
    )

    return ordered[
        rank - 1
    ]


def compute_timing(
    rows: list[
        dict[str, Any]
    ],
) -> dict[str, float | None]:
    values = [
        float(
            row[
                "elapsed_ms"
            ]
        )
        for row in rows
        if (
            row.get(
                "status"
            )
            == "completed"
        )
    ]

    if not values:
        return {
            "count": 0,
            "mean_ms": None,
            "median_ms": None,
            "min_ms": None,
            "max_ms": None,
            "p95_ms": None,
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


def compare_with_reference(
    metrics: dict[str, Any],
) -> dict[str, Any]:
    result: dict[
        str,
        Any,
    ] = {}

    for metric_name, reference in (
        REFERENCE_METRICS.items()
    ):
        actual = metrics.get(
            metric_name
        )

        if actual is None:
            result[
                metric_name
            ] = {
                "actual":
                    None,

                "reference":
                    reference,

                "delta_percentage_points":
                    None,

                "relative_difference_percent":
                    None,
            }

            continue

        delta_pp = (
            actual
            - reference
        ) * 100.0

        relative_difference = (
            (
                actual
                - reference
            )
            / reference
            * 100.0
        )

        result[
            metric_name
        ] = {
            "actual":
                actual,

            "reference":
                reference,

            "delta_percentage_points":
                delta_pp,

            "relative_difference_percent":
                relative_difference,
        }

    return result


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


def write_csv(
    path: Path,
    rows: list[
        dict[str, Any]
    ],
) -> None:
    path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    with path.open(
        "w",
        encoding="utf-8-sig",
        newline="",
    ) as file:
        writer = csv.DictWriter(
            file,
            fieldnames=RESULT_FIELDS,
            extrasaction="ignore",
        )

        writer.writeheader()
        writer.writerows(
            rows
        )


def write_markdown_summary(
    path: Path,
    *,
    total_rows: int,
    completed_rows: int,
    error_rows: int,
    screening: dict[str, Any] | None,
    high_confidence: dict[str, Any] | None,
    timing: dict[str, Any],
    comparison: dict[str, Any] | None,
    analyzer_name: str,
) -> None:
    lines: list[str] = []

    lines.append(
        "# T4.1 — URL validation baseline"
    )

    lines.append(
        ""
    )

    lines.append(
        "Параметры анализатора "
        "в этом эксперименте "
        "не изменялись."
    )

    lines.append(
        ""
    )

    lines.append(
        f"- Всего объектов: "
        f"{total_rows}"
    )

    lines.append(
        f"- Успешно обработано: "
        f"{completed_rows}"
    )

    lines.append(
        f"- Ошибок: "
        f"{error_rows}"
    )

    lines.append(
        f"- Analyzer callable: "
        f"`{analyzer_name}`"
    )

    lines.append(
        ""
    )

    if screening is not None:
        lines.append(
            "## Основной screening "
            "режим: risk >= 25"
        )

        lines.append(
            ""
        )

        lines.append(
            "| Показатель | Значение | "
            "Внешний reference |"
        )

        lines.append(
            "|---|---:|---:|"
        )

        for (
            metric,
            title,
        ) in (
            (
                "recall",
                "Recall",
            ),
            (
                "fnr",
                "FNR",
            ),
            (
                "precision",
                "Precision",
            ),
            (
                "fdr",
                "FDR",
            ),
            (
                "fpr",
                "FPR",
            ),
            (
                "f1",
                "F1",
            ),
        ):
            reference = (
                REFERENCE_METRICS
                .get(
                    metric
                )
            )

            lines.append(
                "| "
                f"{title}"
                " | "
                f"{format_percent(
                    screening.get(
                        metric
                    )
                )}"
                " | "
                f"{format_percent(
                    reference
                )}"
                " |"
            )

        lines.append(
            ""
        )

        lines.append(
            "Confusion matrix: "
            f"TP={screening['tp']}, "
            f"TN={screening['tn']}, "
            f"FP={screening['fp']}, "
            f"FN={screening['fn']}."
        )

        lines.append(
            ""
        )

    if high_confidence is not None:
        lines.append(
            "## Дополнительный "
            "high-confidence режим: "
            "risk >= 60"
        )

        lines.append(
            ""
        )

        lines.append(
            "| Показатель | Значение |"
        )

        lines.append(
            "|---|---:|"
        )

        for (
            metric,
            title,
        ) in (
            (
                "recall",
                "Recall",
            ),
            (
                "fnr",
                "FNR",
            ),
            (
                "precision",
                "Precision",
            ),
            (
                "fpr",
                "FPR",
            ),
            (
                "f1",
                "F1",
            ),
        ):
            lines.append(
                "| "
                f"{title}"
                " | "
                f"{format_percent(
                    high_confidence
                    .get(
                        metric
                    )
                )}"
                " |"
            )

        lines.append(
            ""
        )

        lines.append(
            "Confusion matrix: "
            f"TP={high_confidence['tp']}, "
            f"TN={high_confidence['tn']}, "
            f"FP={high_confidence['fp']}, "
            f"FN={high_confidence['fn']}."
        )

        lines.append(
            ""
        )

    lines.append(
        "## Время анализа URL"
    )

    lines.append(
        ""
    )

    lines.append(
        "| Показатель | Значение |"
    )

    lines.append(
        "|---|---:|"
    )

    lines.append(
        "| Mean | "
        f"{format_number(
            timing.get(
                'mean_ms'
            )
        )} ms |"
    )

    lines.append(
        "| Median | "
        f"{format_number(
            timing.get(
                'median_ms'
            )
        )} ms |"
    )

    lines.append(
        "| Min | "
        f"{format_number(
            timing.get(
                'min_ms'
            )
        )} ms |"
    )

    lines.append(
        "| Max | "
        f"{format_number(
            timing.get(
                'max_ms'
            )
        )} ms |"
    )

    lines.append(
        "| P95 | "
        f"{format_number(
            timing.get(
                'p95_ms'
            )
        )} ms |"
    )

    lines.append(
        ""
    )

    if comparison is not None:
        lines.append(
            "## Сопоставление "
            "с опубликованным benchmark"
        )

        lines.append(
            ""
        )

        lines.append(
            "| Метрика | Наш результат | "
            "Reference | Δ, п.п. |"
        )

        lines.append(
            "|---|---:|---:|---:|"
        )

        for metric in (
            "recall",
            "precision",
            "f1",
        ):
            item = comparison[
                metric
            ]

            lines.append(
                "| "
                f"{metric}"
                " | "
                f"{format_percent(
                    item['actual']
                )}"
                " | "
                f"{format_percent(
                    item['reference']
                )}"
                " | "
                f"{format_number(
                    item[
                        'delta_percentage_points'
                    ]
                )}"
                " |"
            )

        lines.append(
            ""
        )

        lines.append(
            "> Внешний benchmark "
            "получен другой системой "
            "на другой выборке. "
            "Сравнение используется "
            "как ориентир, а не как "
            "строгое доказательство "
            "превосходства."
        )

    path.write_text(
        "\n".join(
            lines
        ),
        encoding="utf-8",
    )


def parse_args(
) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Запуск текущего "
            "URL Analyzer на "
            "validation set "
            "и расчёт "
            "TP/TN/FP/FN, "
            "Recall, Precision, "
            "FPR и F1."
        )
    )

    parser.add_argument(
        "--input",
        type=Path,
        default=(
            DEFAULT_INPUT_PATH
        ),
    )

    parser.add_argument(
        "--tag",
        default=(
            "current_baseline"
        ),
    )

    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help=(
            "Ограничение числа "
            "объектов только для "
            "smoke test."
        ),
    )

    parser.add_argument(
        "--progress-every",
        type=int,
        default=25,
    )

    return parser.parse_args()


def main() -> None:
    args = parse_args()

    RESULTS_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    print(
        "=" * 72
    )

    print(
        "T4.1 — URL VALIDATION "
        "CURRENT BASELINE"
    )

    print(
        "=" * 72
    )

    print(
        "\nВАЖНО:"
    )

    print(
        "- параметры URL Analyzer "
        "не изменяются;"
    )

    print(
        "- final_test "
        "этот runner "
        "не принимает;"
    )

    print(
        "- основной positive: "
        "risk >= 25;"
    )

    print(
        "- дополнительно считаем "
        "strict risk >= 60."
    )

    rows = load_validation_rows(
        args.input
    )

    if args.limit is not None:
        if args.limit <= 0:
            raise ValueError(
                "--limit должен "
                "быть > 0."
            )

        rows = rows[
            :args.limit
        ]

        print(
            "\nSMOKE MODE: "
            f"{len(rows)} объектов."
        )

    (
        analyzer_module,
        analyzer_function,
        analyzer_name,
    ) = resolve_analyzer()

    print(
        "\nAnalyzer: "
        "app.analyzers.url.analyzer."
        f"{analyzer_name}"
    )

    try:
        analyzer_source_path = Path(
            inspect.getsourcefile(
                analyzer_module
            )
            or ""
        )

        analyzer_source_sha256 = (
            sha256_file(
                analyzer_source_path
            )
            if (
                analyzer_source_path
                .exists()
            )
            else None
        )

    except Exception:
        analyzer_source_path = Path(
            ""
        )

        analyzer_source_sha256 = None

    results: list[
        dict[str, Any]
    ] = []

    total = len(
        rows
    )

    print(
        f"\nЗапускаем {total} URL..."
    )

    experiment_started = (
        time.perf_counter()
    )

    for index, row in enumerate(
        rows,
        start=1,
    ):
        result = analyze_one(
            row,
            analyzer_function,
        )

        results.append(
            result
        )

        if (
            index == 1
            or index == total
            or (
                args.progress_every > 0
                and index
                % args.progress_every
                == 0
            )
        ):
            errors_so_far = sum(
                1
                for item
                in results
                if (
                    item[
                        "status"
                    ]
                    != "completed"
                )
            )

            print(
                f"[{index:>4}/{total}] "
                f"errors="
                f"{errors_so_far}"
            )

    total_elapsed_s = (
        time.perf_counter()
        - experiment_started
    )

    completed = [
        row
        for row in results
        if (
            row[
                "status"
            ]
            == "completed"
        )
    ]

    errors = [
        row
        for row in results
        if (
            row[
                "status"
            ]
            != "completed"
        )
    ]

    timing = compute_timing(
        results
    )

    screening_metrics = None
    high_confidence_metrics = None
    comparison = None

    # Качество считаем только
    # если не потеряли ни одного
    # объекта из validation set.
    #
    # Иначе denominator изменится,
    # а эксперимент нельзя считать
    # завершённым.
    if not errors:
        screening_metrics = (
            compute_confusion_metrics(
                completed,
                prediction_field=(
                    "prediction_screening"
                ),
            )
        )

        high_confidence_metrics = (
            compute_confusion_metrics(
                completed,
                prediction_field=(
                    "prediction_high_confidence"
                ),
            )
        )

        comparison = (
            compare_with_reference(
                screening_metrics
            )
        )

    tag = (
        str(
            args.tag
        )
        .strip()
        .replace(
            " ",
            "_",
        )
    )

    if not tag:
        tag = (
            "current_baseline"
        )

    csv_path = (
        RESULTS_DIR
        / (
            f"url_validation_"
            f"{tag}.csv"
        )
    )

    json_path = (
        RESULTS_DIR
        / (
            f"url_validation_"
            f"{tag}_metrics.json"
        )
    )

    markdown_path = (
        RESULTS_DIR
        / (
            f"url_validation_"
            f"{tag}_summary.md"
        )
    )

    write_csv(
        csv_path,
        results,
    )

    report = {
        "experiment_stage":
            "T4.1",

        "experiment_name":
            (
                "URL validation "
                "current baseline"
            ),

        "created_at_utc":
            datetime.now(
                timezone.utc
            ).isoformat(),

        "input": {
            "path":
                str(
                    args.input
                ),

            "sha256":
                sha256_file(
                    args.input
                ),

            "rows":
                total,

            "split":
                "validation",
        },

        "experiment_design": {
            "parameter_tuning":
                False,

            "screening_positive_rule":
                (
                    "final_score >= 25"
                ),

            "high_confidence_positive_rule":
                (
                    "final_score >= 60"
                ),

            "screening_interpretation":
                (
                    "LOW is negative; "
                    "MEDIUM/HIGH are "
                    "treated as detected "
                    "or requiring attention."
                ),

            "final_test_used":
                False,
        },

        "analyzer": {
            "module":
                (
                    "app.analyzers."
                    "url.analyzer"
                ),

            "callable":
                analyzer_name,

            "source_path":
                str(
                    analyzer_source_path
                ),

            "source_sha256":
                analyzer_source_sha256,
        },

        "environment": {
            "python":
                sys.version,

            "platform":
                platform.platform(),
        },

        "execution": {
            "requested_rows":
                total,

            "completed_rows":
                len(
                    completed
                ),

            "error_rows":
                len(
                    errors
                ),

            "error_rate":
                (
                    len(
                        errors
                    )
                    / total
                    if total
                    else None
                ),

            "total_elapsed_s":
                total_elapsed_s,
        },

        "timing":
            timing,

        "screening_metrics":
            screening_metrics,

        "high_confidence_metrics":
            high_confidence_metrics,

        "published_reference": {
            "recall":
                0.961,

            "precision":
                0.965,

            "f1":
                0.963,

            "fnr":
                0.039,

            "fdr":
                0.035,

            "note":
                (
                    "External benchmark "
                    "from another hybrid "
                    "phishing detection "
                    "study. It is not "
                    "an organizational "
                    "before/after baseline."
                ),
        },

        "screening_reference_comparison":
            comparison,

        "important_notes": [
            (
                "FDR = FP/(TP+FP) "
                "and is not the same "
                "metric as FPR = "
                "FP/(FP+TN)."
            ),

            (
                "If any URL analysis "
                "fails, quality metrics "
                "are intentionally not "
                "treated as final for "
                "this run."
            ),

            (
                "The final test set "
                "must remain unused "
                "until all parameter "
                "validation has been "
                "completed and the "
                "configuration frozen."
            ),
        ],
    }

    json_path.write_text(
        json.dumps(
            report,
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    write_markdown_summary(
        markdown_path,
        total_rows=total,
        completed_rows=(
            len(
                completed
            )
        ),
        error_rows=(
            len(
                errors
            )
        ),
        screening=(
            screening_metrics
        ),
        high_confidence=(
            high_confidence_metrics
        ),
        timing=timing,
        comparison=comparison,
        analyzer_name=(
            analyzer_name
        ),
    )

    print(
        "\n"
        + "=" * 72
    )

    print(
        "РЕЗУЛЬТАТ T4.1"
    )

    print(
        "=" * 72
    )

    print(
        f"Completed: "
        f"{len(completed)}/{total}"
    )

    print(
        f"Errors: "
        f"{len(errors)}"
    )

    if screening_metrics:
        print(
            "\nSCREENING "
            "(risk >= 25)"
        )

        print(
            "TP={tp} TN={tn} "
            "FP={fp} FN={fn}".format(
                **screening_metrics
            )
        )

        print(
            "Recall:    "
            f"{format_percent(
                screening_metrics[
                    'recall'
                ]
            )}"
        )

        print(
            "FNR:       "
            f"{format_percent(
                screening_metrics[
                    'fnr'
                ]
            )}"
        )

        print(
            "Precision: "
            f"{format_percent(
                screening_metrics[
                    'precision'
                ]
            )}"
        )

        print(
            "FDR:       "
            f"{format_percent(
                screening_metrics[
                    'fdr'
                ]
            )}"
        )

        print(
            "FPR:       "
            f"{format_percent(
                screening_metrics[
                    'fpr'
                ]
            )}"
        )

        print(
            "F1:        "
            f"{format_percent(
                screening_metrics[
                    'f1'
                ]
            )}"
        )

    if high_confidence_metrics:
        print(
            "\nHIGH-CONFIDENCE "
            "(risk >= 60)"
        )

        print(
            "TP={tp} TN={tn} "
            "FP={fp} FN={fn}".format(
                **high_confidence_metrics
            )
        )

        print(
            "Recall:    "
            f"{format_percent(
                high_confidence_metrics[
                    'recall'
                ]
            )}"
        )

        print(
            "Precision: "
            f"{format_percent(
                high_confidence_metrics[
                    'precision'
                ]
            )}"
        )

        print(
            "FPR:       "
            f"{format_percent(
                high_confidence_metrics[
                    'fpr'
                ]
            )}"
        )

        print(
            "F1:        "
            f"{format_percent(
                high_confidence_metrics[
                    'f1'
                ]
            )}"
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
        "\nCSV: "
        f"{csv_path}"
    )

    print(
        "JSON: "
        f"{json_path}"
    )

    print(
        "Summary: "
        f"{markdown_path}"
    )

    if errors:
        print(
            "\nВНИМАНИЕ: "
            "есть ошибки обработки. "
            "Метрики качества "
            "этого запуска нельзя "
            "считать итоговыми."
        )

        print(
            "\nПервые ошибки:"
        )

        for item in errors[:10]:
            print(
                "- "
                f"{item['sample_id']}: "
                f"{item['error_type']}: "
                f"{item['error_message']}"
            )

    else:
        print(
            "\nValidation baseline "
            "успешно рассчитан."
        )

        print(
            "Параметры пока "
            "НЕ МЕНЯЕМ."
        )


if __name__ == "__main__":
    main()