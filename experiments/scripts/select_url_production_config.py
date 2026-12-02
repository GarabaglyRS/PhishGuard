from __future__ import annotations

import csv
from pathlib import Path


PROJECT_ROOT = Path(
    __file__
).resolve().parents[2]

GRID_PATH = (
    PROJECT_ROOT
    / "experiments"
    / "results"
    / "url_candidate_config_grid.csv"
)


BASELINE_RECALL = 0.83
BASELINE_PRECISION = 0.6409
BASELINE_FPR = 0.465
BASELINE_F1 = 0.7233

PRODUCTION_SCREENING_THRESHOLD = 25


def as_float(
    row: dict[str, str],
    key: str,
) -> float:
    return float(
        row[key]
    )


def main() -> None:
    if not GRID_PATH.exists():
        raise FileNotFoundError(
            f"Не найден grid: {GRID_PATH}"
        )

    with GRID_PATH.open(
        "r",
        encoding="utf-8-sig",
        newline="",
    ) as file:
        rows = list(
            csv.DictReader(
                file
            )
        )

    production_compatible = [
        row
        for row in rows
        if int(
            float(
                row[
                    "screening_threshold"
                ]
            )
        )
        == PRODUCTION_SCREENING_THRESHOLD
    ]

    dominating = [
        row
        for row in production_compatible
        if (
            as_float(
                row,
                "recall",
            )
            >= BASELINE_RECALL

            and as_float(
                row,
                "precision",
            )
            > BASELINE_PRECISION

            and as_float(
                row,
                "fpr",
            )
            < BASELINE_FPR

            and as_float(
                row,
                "f1",
            )
            > BASELINE_F1
        )
    ]

    dominating.sort(
        key=lambda row: (
            -as_float(
                row,
                "f1",
            ),
            -as_float(
                row,
                "recall",
            ),
            as_float(
                row,
                "fpr",
            ),
            -as_float(
                row,
                "precision",
            ),
        )
    )

    print(
        "=" * 72
    )
    print(
        "PRODUCTION-COMPATIBLE "
        "URL CONFIG SELECTION"
    )
    print(
        "=" * 72
    )

    print(
        "\nDecision threshold "
        "фиксирован: 25"
    )

    print(
        "Проверено конфигураций: "
        f"{len(production_compatible)}"
    )

    print(
        "Доминируют baseline: "
        f"{len(dominating)}"
    )

    if not dominating:
        print(
            "\nПодходящей конфигурации "
            "при decision threshold=25 "
            "НЕ найдено."
        )

        print(
            "\nТогда следующий выбор:"
        )

        print(
            "1. оставить production "
            "границу 25 и старую "
            "конфигурацию;"
        )

        print(
            "или"
        )

        print(
            "2. формально ввести "
            "отдельный URL detection "
            "threshold=39."
        )

        return

    best = dominating[0]

    print(
        "\n"
        + "=" * 72
    )
    print(
        "BEST PRODUCTION-COMPATIBLE "
        "CANDIDATE"
    )
    print(
        "=" * 72
    )

    print(
        "\nML threshold: "
        f"{float(best['ml_threshold']):.6f}"
    )

    print(
        "Weights H/ML/TI: "
        f"{float(best['w_heuristic']):.2f}/"
        f"{float(best['w_ml']):.2f}/"
        f"{float(best['w_ti']):.2f}"
    )

    print(
        "Decision threshold: "
        f"{int(float(best['screening_threshold']))}"
    )

    print(
        "\nTP={tp} TN={tn} "
        "FP={fp} FN={fn}".format(
            **best
        )
    )

    print(
        "\nRecall:    "
        f"{as_float(best, 'recall') * 100:.2f}%"
    )

    print(
        "FNR:       "
        f"{as_float(best, 'fnr') * 100:.2f}%"
    )

    print(
        "Precision: "
        f"{as_float(best, 'precision') * 100:.2f}%"
    )

    print(
        "FPR:       "
        f"{as_float(best, 'fpr') * 100:.2f}%"
    )

    print(
        "F1:        "
        f"{as_float(best, 'f1') * 100:.2f}%"
    )

    print(
        "\nDELTA vs BASELINE"
    )

    print(
        "Recall:    "
        f"{(
            as_float(best, 'recall')
            - BASELINE_RECALL
        ) * 100:+.2f} p.p."
    )

    print(
        "Precision: "
        f"{(
            as_float(best, 'precision')
            - BASELINE_PRECISION
        ) * 100:+.2f} p.p."
    )

    print(
        "FPR:       "
        f"{(
            as_float(best, 'fpr')
            - BASELINE_FPR
        ) * 100:+.2f} p.p."
    )

    print(
        "F1:        "
        f"{(
            as_float(best, 'f1')
            - BASELINE_F1
        ) * 100:+.2f} p.p."
    )

    print(
        "\nЭто кандидат, который "
        "можно внедрить без изменения "
        "существующей границы "
        "LOW/MEDIUM = 25."
    )


if __name__ == "__main__":
    main()