from __future__ import annotations

import argparse
import csv
import json
import math
import os
import platform
import statistics
import sys
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


# Положить файл в:
# experiments/scripts/run_t7_deep_benchmark.py
PROJECT_ROOT = Path(__file__).resolve().parents[2]
TEST_FILES_DIR = PROJECT_ROOT / "test_files"
RESULTS_DIR = PROJECT_ROOT / "experiments" / "results"

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.analyzers.file.deep_document_nlp_service import analyze_document_with_deep_nlp
from app.analyzers.file.inspector import inspect_file
from app.analyzers.file.pdf_parser import parse_pdf_content


TRUE_VALUES = {"true", "1", "yes", "on"}


@dataclass
class Measurement:
    scenario: str
    iteration: int
    page_count: int | None
    extracted_text_length: int | None
    candidate_fragment_count: int | None
    selected_fragment_count: int | None
    status: str | None
    decision: str | None
    risk_score: float | int | None
    inspect_ms: float
    parse_ms: float
    deep_nlp_ms: float
    model_inference_seconds: float | None
    total_ms: float


def env_enabled(name: str, default: bool = False) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in TRUE_VALUES


def require_environment() -> None:
    if not env_enabled("DEEP_DOCUMENT_NLP_ENABLED"):
        raise RuntimeError(
            "DEEP_DOCUMENT_NLP_ENABLED должен быть true. "
            "Не меняйте настройки вслепую — пришлите ошибку в чат."
        )


def load_pdf(filename: str) -> bytes:
    path = TEST_FILES_DIR / filename
    if not path.exists():
        raise FileNotFoundError(f"Не найден тестовый файл: {path}")
    return path.read_bytes()


def run_pipeline(
    raw_pdf: bytes,
    filename: str,
    scenario: str,
    iteration: int,
) -> Measurement:
    total_started = time.perf_counter_ns()

    inspect_started = time.perf_counter_ns()
    inspection = inspect_file(raw_file=raw_pdf, filename=filename)
    inspect_finished = time.perf_counter_ns()

    if inspection.detected_type != "pdf":
        raise RuntimeError(
            f"{filename}: ожидался PDF, detected_type={inspection.detected_type!r}"
        )

    parse_started = time.perf_counter_ns()
    parsed = parse_pdf_content(raw_pdf)
    parse_finished = time.perf_counter_ns()

    deep_started = time.perf_counter_ns()
    result = analyze_document_with_deep_nlp(parsed.extracted_text)
    deep_finished = time.perf_counter_ns()

    total_finished = time.perf_counter_ns()

    if result.status not in {"available", "empty"}:
        raise RuntimeError(
            f"{scenario}: Deep вернул status={result.status!r}. "
            "Такой прогон нельзя включать в штатный benchmark."
        )

    return Measurement(
        scenario=scenario,
        iteration=iteration,
        page_count=getattr(parsed, "page_count", None),
        extracted_text_length=getattr(parsed, "extracted_text_length", None),
        candidate_fragment_count=getattr(result, "candidate_fragment_count", None),
        selected_fragment_count=getattr(result, "selected_fragment_count", None),
        status=getattr(result, "status", None),
        decision=getattr(result, "decision", None),
        risk_score=getattr(result, "risk_score", None),
        inspect_ms=(inspect_finished - inspect_started) / 1_000_000.0,
        parse_ms=(parse_finished - parse_started) / 1_000_000.0,
        deep_nlp_ms=(deep_finished - deep_started) / 1_000_000.0,
        model_inference_seconds=getattr(result, "inference_seconds", None),
        total_ms=(total_finished - total_started) / 1_000_000.0,
    )


def nearest_rank_p95(values: list[float]) -> float:
    ordered = sorted(values)
    n = len(ordered)
    rank = math.ceil(0.95 * n)
    return ordered[rank - 1]


def summarize(values: list[float]) -> dict[str, float | int]:
    n = len(values)
    mean_value = statistics.fmean(values)
    median_value = statistics.median(values)
    stdev_value = statistics.stdev(values) if n >= 2 else 0.0
    cv = (stdev_value / mean_value * 100.0) if mean_value else 0.0
    return {
        "n": n,
        "mean_ms": round(mean_value, 3),
        "median_ms": round(median_value, 3),
        "min_ms": round(min(values), 3),
        "max_ms": round(max(values), 3),
        "p95_ms": round(nearest_rank_p95(values), 3),
        "stdev_ms": round(stdev_value, 3),
        "cv_percent": round(cv, 2),
    }


def write_measurements_csv(path: Path, rows: list[Measurement]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=list(asdict(rows[0]).keys()),
        )
        writer.writeheader()
        for row in rows:
            writer.writerow(asdict(row))


def write_summary_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        fieldnames = [
            "scenario",
            "n",
            "mean_ms",
            "median_ms",
            "min_ms",
            "max_ms",
            "p95_ms",
            "stdev_ms",
            "cv_percent",
            "mean_deep_nlp_ms",
            "mean_parse_ms",
            "mean_inference_seconds",
            "page_count",
            "extracted_text_length",
            "candidate_fragment_count",
            "selected_fragment_count",
            "risk_score",
            "decision",
        ]
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key) for key in fieldnames})


def main() -> int:
    parser = argparse.ArgumentParser(
        description="T7.1B formal PDF Deep timing benchmark."
    )
    parser.add_argument(
        "--runs",
        type=int,
        default=20,
        help="Число ИЗМЕРЯЕМЫХ запусков каждого сценария. Зафиксировано: 20.",
    )
    parser.add_argument(
        "--warmup",
        type=int,
        default=1,
        help="Число разогревочных запусков КАЖДОГО сценария. По умолчанию 1.",
    )
    args = parser.parse_args()

    if args.runs != 20:
        raise ValueError(
            "Для формального T7.1B число измеряемых запусков заранее "
            "зафиксировано равным 20. Запускайте без изменения --runs."
        )
    if args.warmup != 1:
        raise ValueError(
            "Для формального T7.1B заранее зафиксирован 1 разогревочный "
            "запуск каждого сценария."
        )

    require_environment()

    scenarios = [
        ("small_pdf_1_page", "small.pdf", load_pdf("small.pdf")),
        (
            "document19_pdf_19_pages",
            "document19.pdf",
            load_pdf("document19.pdf"),
        ),
    ]

    print("T7.1B — FORMAL PDF Deep timing benchmark")
    print(f"Project root: {PROJECT_ROOT}")
    print("Измеряемых запусков на сценарий: 20")
    print("Разогревочных запусков на сценарий: 1 (не включается)")
    print("P95: nearest-rank = x_(ceil(0.95*N))\n")

    for scenario, filename, raw_pdf in scenarios:
        print(f"Разогрев: {scenario}")
        _ = run_pipeline(
            raw_pdf=raw_pdf,
            filename=filename,
            scenario=f"{scenario}_WARMUP_EXCLUDED",
            iteration=0,
        )
    print("Разогрев завершён.\n")

    rows: list[Measurement] = []

    for iteration in range(1, args.runs + 1):
        for scenario, filename, raw_pdf in scenarios:
            print(f"Запуск {iteration}/{args.runs}: {scenario}")
            row = run_pipeline(
                raw_pdf=raw_pdf,
                filename=filename,
                scenario=scenario,
                iteration=iteration,
            )
            rows.append(row)
            print(
                "  total={:.3f} s | deep_nlp={:.3f} s | parse={:.3f} s | "
                "fragments={}/{} | risk={} | decision={}".format(
                    row.total_ms / 1000.0,
                    row.deep_nlp_ms / 1000.0,
                    row.parse_ms / 1000.0,
                    row.selected_fragment_count,
                    row.candidate_fragment_count,
                    row.risk_score,
                    row.decision,
                )
            )

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    measurements_csv = RESULTS_DIR / "t7_deep_benchmark_measurements.csv"
    summary_csv = RESULTS_DIR / "t7_deep_benchmark_summary.csv"
    summary_json = RESULTS_DIR / "t7_deep_benchmark_summary.json"
    summary_md = RESULTS_DIR / "t7_deep_benchmark_summary.md"

    write_measurements_csv(measurements_csv, rows)

    summary_rows: list[dict[str, Any]] = []
    for scenario, _, _ in scenarios:
        scenario_rows = [row for row in rows if row.scenario == scenario]
        total_values = [row.total_ms for row in scenario_rows]
        summary = {"scenario": scenario, **summarize(total_values)}
        summary.update(
            {
                "mean_deep_nlp_ms": round(
                    statistics.fmean(row.deep_nlp_ms for row in scenario_rows), 3
                ),
                "mean_parse_ms": round(
                    statistics.fmean(row.parse_ms for row in scenario_rows), 3
                ),
                "mean_inference_seconds": round(
                    statistics.fmean(
                        row.model_inference_seconds
                        for row in scenario_rows
                        if row.model_inference_seconds is not None
                    ),
                    6,
                ),
                "page_count": scenario_rows[0].page_count,
                "extracted_text_length": scenario_rows[0].extracted_text_length,
                "candidate_fragment_count": scenario_rows[0].candidate_fragment_count,
                "selected_fragment_count": scenario_rows[0].selected_fragment_count,
                "risk_score": scenario_rows[0].risk_score,
                "decision": scenario_rows[0].decision,
            }
        )
        summary_rows.append(summary)

    write_summary_csv(summary_csv, summary_rows)

    metadata: dict[str, Any] = {
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "stage": "T7.1B formal PDF Deep timing benchmark",
        "runs_per_scenario": 20,
        "warmup_runs_per_scenario": 1,
        "timer": "time.perf_counter_ns",
        "p95_method": "nearest-rank: x_(ceil(0.95*N)) after ascending sort",
        "p95_rank_for_n20": 19,
        "python_version": platform.python_version(),
        "platform": platform.platform(),
        "processor": platform.processor(),
        "logical_cpu_count": os.cpu_count(),
        "environment": {
            "DEEP_DOCUMENT_NLP_ENABLED": os.getenv("DEEP_DOCUMENT_NLP_ENABLED"),
            "TEXT_NLP_MODEL": os.getenv("TEXT_NLP_MODEL"),
        },
    }

    try:
        import torch

        metadata["torch"] = {
            "version": getattr(torch, "__version__", None),
            "cuda_available": bool(torch.cuda.is_available()),
            "cuda_device_name": (
                torch.cuda.get_device_name(0)
                if torch.cuda.is_available()
                else None
            ),
        }
    except Exception as error:
        metadata["torch"] = {
            "available": False,
            "error_type": type(error).__name__,
        }

    payload = {
        "metadata": metadata,
        "summary": summary_rows,
    }

    summary_json.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    lines = [
        "# T7.1B — PDF Deep timing benchmark",
        "",
        "| Сценарий | N | Среднее, с | Медиана, с | Min, с | Max, с | P95, с | CV, % |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for row in summary_rows:
        lines.append(
            "| {scenario} | {n} | {mean:.3f} | {median:.3f} | {minv:.3f} | "
            "{maxv:.3f} | {p95:.3f} | {cv:.2f} |".format(
                scenario=row["scenario"],
                n=row["n"],
                mean=row["mean_ms"] / 1000.0,
                median=row["median_ms"] / 1000.0,
                minv=row["min_ms"] / 1000.0,
                maxv=row["max_ms"] / 1000.0,
                p95=row["p95_ms"] / 1000.0,
                cv=row["cv_percent"],
            )
        )

    summary_md.write_text("\n".join(lines) + "\n", encoding="utf-8")

    print("\nФормальный T7.1B завершён. Файлы:")
    for path in [measurements_csv, summary_csv, summary_json, summary_md]:
        print(f"  {path.relative_to(PROJECT_ROOT)}")

    print(
        "\nПришлите t7_deep_benchmark_summary.json и "
        "t7_deep_benchmark_summary.csv."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
