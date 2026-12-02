from __future__ import annotations

import argparse
import csv
import json
import math
import statistics
import sys
import time

from collections import Counter
from datetime import datetime, timezone
from pathlib import Path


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
)
from app.services.risk_engine import (  # noqa: E402
    calculate_ml_risk_score,
)


EXPERIMENT_ROOT = (
    PROJECT_ROOT
    / "experiments"
)

VALIDATION_PATH = (
    EXPERIMENT_ROOT
    / "data"
    / "prepared"
    / "url_validation.csv"
)

BASELINE_PATH = (
    EXPERIMENT_ROOT
    / "results"
    / "url_validation_current_baseline.csv"
)

RESULTS_DIR = (
    EXPERIMENT_ROOT
    / "results"
)


OUTPUT_FIELDS = [
    "sample_id",
    "true_label",
    "label",
    "source",
    "registered_domain",
    "url_sha256",

    "baseline_score",
    "baseline_case_t25",

    "rerun_score",
    "score_delta",
    "score_changed",
    "risk_level",

    "heuristic_score",

    "ml_status",
    "ml_probability",
    "ml_threshold",
    "ml_predicted_phishing",
    "ml_risk_score",

    "ti_status",
    "ti_matched",
    "ti_risk_score",
    "ti_providers",
    "local_ti_status",
    "gsb_status",

    "score_before_trust",
    "trust_adjustment",

    "evidence_codes",

    "elapsed_ms",

    "status",
    "error_type",
    "error_message",
]


def as_float(
    value,
) -> float | None:

    if value is None:
        return None

    text = str(
        value
    ).strip()

    if not text:
        return None

    try:
        result = float(
            text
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


def load_baseline_index(
    path: Path,
) -> dict[
    str,
    dict[str, str],
]:

    rows = load_csv(
        path
    )

    result: dict[
        str,
        dict[str, str],
    ] = {}

    for row in rows:

        sample_id = str(
            row.get(
                "sample_id",
                "",
            )
        ).strip()

        if not sample_id:
            continue

        if (
            row.get(
                "status"
            )
            != "completed"
        ):
            raise RuntimeError(
                "Baseline содержит ошибку "
                f"для {sample_id}. "
                "Сначала baseline должен "
                "быть полностью успешным."
            )

        result[
            sample_id
        ] = row

    return result


def classify_case(
    label: int,
    score: float,
    threshold: float = 25.0,
) -> str:

    prediction = int(
        score
        >= threshold
    )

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


def median_or_none(
    values: list[float],
) -> float | None:

    if not values:
        return None

    return statistics.median(
        values
    )


def format_number(
    value: float | None,
    digits: int = 4,
) -> str:

    if value is None:
        return "—"

    return (
        f"{value:.{digits}f}"
    )


def write_csv(
    path: Path,
    rows: list[
        dict[str, object]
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
                OUTPUT_FIELDS
            ),
            extrasaction="ignore",
        )

        writer.writeheader()

        writer.writerows(
            rows
        )


def build_group_summary(
    rows: list[
        dict[str, object]
    ],
) -> dict[
    str,
    object,
]:

    groups = {
        "TP": [],
        "TN": [],
        "FP": [],
        "FN": [],
    }

    for row in rows:

        if (
            row.get(
                "status"
            )
            != "completed"
        ):
            continue

        groups[
            str(
                row[
                    "baseline_case_t25"
                ]
            )
        ].append(
            row
        )

    result: dict[
        str,
        object,
    ] = {}

    numeric_fields = [
        "baseline_score",
        "rerun_score",
        "heuristic_score",
        "ml_probability",
        "ml_threshold",
        "ml_risk_score",
        "ti_risk_score",
        "score_before_trust",
        "trust_adjustment",
    ]

    for (
        group_name,
        group_rows,
    ) in groups.items():

        medians: dict[
            str,
            float | None,
        ] = {}

        for field in (
            numeric_fields
        ):

            values = [
                value
                for row
                in group_rows

                if (
                    value :=
                    as_float(
                        row.get(
                            field
                        )
                    )
                )
                is not None
            ]

            medians[
                field
            ] = median_or_none(
                values
            )

        ml_statuses = Counter(
            str(
                row.get(
                    "ml_status",
                    "",
                )
            )
            for row
            in group_rows
        )

        ti_statuses = Counter(
            str(
                row.get(
                    "ti_status",
                    "",
                )
            )
            for row
            in group_rows
        )

        ti_matches = sum(
            1
            for row
            in group_rows

            if str(
                row.get(
                    "ti_matched",
                    "",
                )
            ).lower()
            == "true"
        )

        result[
            group_name
        ] = {
            "count":
                len(
                    group_rows
                ),

            "medians":
                medians,

            "ml_status_counts":
                dict(
                    ml_statuses
                ),

            "ti_status_counts":
                dict(
                    ti_statuses
                ),

            "ti_match_count":
                ti_matches,
        }

    return result


def parse_args(
) -> argparse.Namespace:

    parser = argparse.ArgumentParser(
        description=(
            "Повторный validation-прогон "
            "URL Analyzer для точного "
            "сохранения ML/TI/trust "
            "компонентов и проверки "
            "стабильности score."
        )
    )

    parser.add_argument(
        "--validation",
        type=Path,
        default=(
            VALIDATION_PATH
        ),
    )

    parser.add_argument(
        "--baseline",
        type=Path,
        default=(
            BASELINE_PATH
        ),
    )

    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help=(
            "Только для smoke test."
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

    validation_rows = (
        load_csv(
            args.validation
        )
    )

    baseline_index = (
        load_baseline_index(
            args.baseline
        )
    )

    if args.limit is not None:

        if args.limit <= 0:
            raise ValueError(
                "--limit должен быть > 0"
            )

        validation_rows = (
            validation_rows[
                :args.limit
            ]
        )

    print(
        "=" * 72
    )

    print(
        "T4.3 — URL COMPONENT TELEMETRY"
    )

    print(
        "=" * 72
    )

    print(
        f"Validation rows: "
        f"{len(validation_rows)}"
    )

    print(
        "Рабочие параметры "
        "анализатора НЕ изменяются."
    )

    print(
        "Final test НЕ используется.\n"
    )


    results: list[
        dict[str, object]
    ] = []


    for (
        index,
        row,
    ) in enumerate(
        validation_rows,
        start=1,
    ):

        sample_id = str(
            row[
                "sample_id"
            ]
        )

        baseline = (
            baseline_index.get(
                sample_id
            )
        )

        if baseline is None:
            raise RuntimeError(
                f"Для {sample_id} "
                "нет строки в "
                "current baseline."
            )

        baseline_score = float(
            baseline[
                "final_score"
            ]
        )

        label = int(
            row[
                "label"
            ]
        )

        started = (
            time.perf_counter()
        )

        base: dict[
            str,
            object,
        ] = {
            "sample_id":
                sample_id,

            "true_label":
                row[
                    "true_label"
                ],

            "label":
                label,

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

            "baseline_score":
                baseline_score,

            "baseline_case_t25":
                classify_case(
                    label,
                    baseline_score,
                    25.0,
                ),
        }

        try:

            result = analyze_url(
                row[
                    "url"
                ]
            )

            elapsed_ms = (
                time.perf_counter()
                - started
            ) * 1000.0

            ml = (
                result.ml_analysis
            )

            ti = (
                result
                .threat_intelligence
            )

            if (
                ml.status
                == "available"

                and ml.probability
                is not None

                and ml.threshold
                is not None
            ):

                ml_risk_score = (
                    calculate_ml_risk_score(
                        ml_probability=(
                            ml.probability
                        ),

                        ml_threshold=(
                            ml.threshold
                        ),
                    )
                )

            else:
                ml_risk_score = None

            rerun_score = float(
                result.score
            )

            score_delta = (
                rerun_score
                - baseline_score
            )

            evidence_codes = (
                "|".join(
                    sorted(
                        {
                            item.code
                            for item
                            in result.evidence
                        }
                    )
                )
            )

            provider_statuses = (
                ti.provider_statuses
                or {}
            )

            output = {
                **base,

                "rerun_score":
                    rerun_score,

                "score_delta":
                    score_delta,

                "score_changed":
                    bool(
                        score_delta
                        != 0
                    ),

                "risk_level":
                    result.risk_level,

                "heuristic_score":
                    result
                    .heuristic_score,

                "ml_status":
                    ml.status,

                "ml_probability":
                    (
                        ""
                        if ml.probability
                        is None

                        else ml.probability
                    ),

                "ml_threshold":
                    (
                        ""
                        if ml.threshold
                        is None

                        else ml.threshold
                    ),

                "ml_predicted_phishing":
                    (
                        ""
                        if (
                            ml
                            .predicted_phishing
                            is None
                        )

                        else (
                            ml
                            .predicted_phishing
                        )
                    ),

                "ml_risk_score":
                    (
                        ""
                        if ml_risk_score
                        is None

                        else ml_risk_score
                    ),

                "ti_status":
                    ti.status,

                "ti_matched":
                    ti.matched,

                "ti_risk_score":
                    (
                        ""
                        if ti.risk_score
                        is None

                        else (
                            ti.risk_score
                        )
                    ),

                "ti_providers":
                    "|".join(
                        ti.providers
                    ),

                "local_ti_status":
                    provider_statuses.get(
                        "local_indicators",
                        "",
                    ),

                "gsb_status":
                    provider_statuses.get(
                        "google_safe_browsing_v5",
                        "",
                    ),

                "score_before_trust":
                    result
                    .score_before_trust,

                "trust_adjustment":
                    result
                    .trust_adjustment,

                "evidence_codes":
                    evidence_codes,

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

                "rerun_score":
                    "",

                "score_delta":
                    "",

                "score_changed":
                    "",

                "risk_level":
                    "",

                "heuristic_score":
                    "",

                "ml_status":
                    "",

                "ml_probability":
                    "",

                "ml_threshold":
                    "",

                "ml_predicted_phishing":
                    "",

                "ml_risk_score":
                    "",

                "ti_status":
                    "",

                "ti_matched":
                    "",

                "ti_risk_score":
                    "",

                "ti_providers":
                    "",

                "local_ti_status":
                    "",

                "gsb_status":
                    "",

                "score_before_trust":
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

        results.append(
            output
        )

        if (
            index == 1

            or index
            == len(
                validation_rows
            )

            or (
                args.progress_every
                > 0

                and index
                % args.progress_every
                == 0
            )
        ):

            errors = sum(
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
                f"[{index:>4}/"
                f"{len(validation_rows)}] "
                f"errors={errors}"
            )


    completed = [
        row
        for row
        in results

        if (
            row.get(
                "status"
            )
            == "completed"
        )
    ]

    errors = [
        row
        for row
        in results

        if (
            row.get(
                "status"
            )
            != "completed"
        )
    ]


    changed = [
        row
        for row
        in completed

        if bool(
            row.get(
                "score_changed"
            )
        )
    ]


    absolute_deltas = [
        abs(
            float(
                row[
                    "score_delta"
                ]
            )
        )
        for row
        in completed
    ]


    group_summary = (
        build_group_summary(
            completed
        )
    )


    output_csv = (
        RESULTS_DIR
        / (
            "url_validation_"
            "component_telemetry.csv"
        )
    )

    output_json = (
        RESULTS_DIR
        / (
            "url_validation_"
            "component_telemetry_"
            "summary.json"
        )
    )


    write_csv(
        output_csv,
        results,
    )


    report = {
        "experiment_stage":
            "T4.3",

        "created_at_utc":
            datetime.now(
                timezone.utc
            ).isoformat(),

        "rows":
            len(
                results
            ),

        "completed":
            len(
                completed
            ),

        "errors":
            len(
                errors
            ),

        "methodology": {
            "purpose":
                (
                    "Capture exact nested "
                    "ML/TI/trust outputs "
                    "from the current "
                    "URL Analyzer and "
                    "compare a rerun with "
                    "the frozen baseline."
                ),

            "parameters_changed":
                False,

            "final_test_used":
                False,

            "baseline_error_groups":
                (
                    "TP/TN/FP/FN "
                    "at score >= 25"
                ),
        },

        "rerun_stability": {
            "score_changed_count":
                len(
                    changed
                ),

            "score_unchanged_count":
                (
                    len(
                        completed
                    )
                    - len(
                        changed
                    )
                ),

            "max_absolute_score_delta":
                (
                    max(
                        absolute_deltas
                    )
                    if absolute_deltas
                    else None
                ),

            "median_absolute_score_delta":
                (
                    statistics.median(
                        absolute_deltas
                    )
                    if absolute_deltas
                    else None
                ),
        },

        "group_summary":
            group_summary,
    }


    output_json.write_text(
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
        "T4.3 RESULT"
    )

    print(
        "=" * 72
    )

    print(
        f"Completed: "
        f"{len(completed)}/"
        f"{len(results)}"
    )

    print(
        f"Errors: "
        f"{len(errors)}"
    )

    print(
        "Scores changed "
        "vs baseline: "
        f"{len(changed)}"
    )

    print(
        "Median |delta|: "
        f"{format_number(
            report[
                'rerun_stability'
            ][
                'median_absolute_score_delta'
            ]
        )}"
    )

    print(
        "Max |delta|:    "
        f"{format_number(
            report[
                'rerun_stability'
            ][
                'max_absolute_score_delta'
            ]
        )}"
    )


    for group_name in (
        "FP",
        "FN",
        "TP",
        "TN",
    ):

        group = (
            group_summary[
                group_name
            ]
        )

        medians = (
            group[
                "medians"
            ]
        )

        print(
            f"\n{group_name}: "
            f"n={group['count']}"
        )

        print(
            "  heuristic median: "
            f"{format_number(
                medians[
                    'heuristic_score'
                ]
            )}"
        )

        print(
            "  ML probability median: "
            f"{format_number(
                medians[
                    'ml_probability'
                ]
            )}"
        )

        print(
            "  ML risk median: "
            f"{format_number(
                medians[
                    'ml_risk_score'
                ]
            )}"
        )

        print(
            "  TI risk median: "
            f"{format_number(
                medians[
                    'ti_risk_score'
                ]
            )}"
        )

        print(
            "  trust median: "
            f"{format_number(
                medians[
                    'trust_adjustment'
                ]
            )}"
        )

        print(
            "  ML statuses: "
            f"{group[
                'ml_status_counts'
            ]}"
        )

        print(
            "  TI matches: "
            f"{group[
                'ti_match_count'
            ]}"
        )


    print(
        f"\nCSV:  {output_csv}"
    )

    print(
        f"JSON: {output_json}"
    )


    if errors:

        print(
            "\nЕсть ошибки; "
            "сначала разбираем их."
        )

    elif changed:

        print(
            "\nЧасть score изменилась "
            "относительно baseline. "
            "Это нужно учесть как "
            "возможную изменчивость "
            "TI/GSB."
        )

    else:

        print(
            "\nRerun полностью совпал "
            "с baseline по итоговым score."
        )


if __name__ == "__main__":
    main()