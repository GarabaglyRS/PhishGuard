from __future__ import annotations

import argparse
import csv
import json
import os
import platform
import sys
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


# Положить файл в:
# experiments/scripts/run_t7_deep_pilot.py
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
class PilotMeasurement:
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
            "Не меняйте настройки вслепую — если получите эту ошибку, "
            "пришлите её в чат."
        )


def load_pdf(filename: str) -> bytes:
    path = TEST_FILES_DIR / filename
    if not path.exists():
        raise FileNotFoundError(f"Не найден тестовый файл: {path}")
    return path.read_bytes()


def run_deep_pipeline(
    raw_pdf: bytes,
    filename: str,
    scenario: str,
    iteration: int,
) -> PilotMeasurement:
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
            "Пилот нельзя использовать для оценки штатного времени."
        )

    return PilotMeasurement(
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


def write_csv(path: Path, rows: list[PilotMeasurement]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=list(asdict(rows[0]).keys()),
        )
        writer.writeheader()
        for row in rows:
            writer.writerow(asdict(row))


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "T7.1B pilot: оценка порядка времени полного аналитического PDF Deep "
            "перед фиксацией числа повторений основного benchmark."
        )
    )
    parser.add_argument(
        "--runs",
        type=int,
        default=2,
        help=(
            "Число пилотных измерений каждого PDF после глобального разогрева. "
            "По умолчанию 2. Эти значения НЕ являются итоговой статистикой."
        ),
    )
    args = parser.parse_args()

    if args.runs < 1 or args.runs > 5:
        raise ValueError("Для пилота используйте от 1 до 5 запусков на сценарий.")

    require_environment()

    small_pdf = load_pdf("small.pdf")
    document19_pdf = load_pdf("document19.pdf")

    print("T7.1B — пилот PDF Deep")
    print(f"Project root: {PROJECT_ROOT}")
    print(f"Pilot runs per scenario: {args.runs}")
    print("Пилот НЕ используется как итоговая статистика.\n")

    print(
        "Глобальный разогрев модели на small.pdf: 1 запуск. "
        "В измерения НЕ включается."
    )
    _ = run_deep_pipeline(
        small_pdf,
        "small.pdf",
        scenario="GLOBAL_WARMUP_EXCLUDED",
        iteration=0,
    )
    print("Разогрев завершён.\n")

    scenarios = [
        ("small_pdf_1_page", "small.pdf", small_pdf),
        ("document19_pdf_19_pages", "document19.pdf", document19_pdf),
    ]

    rows: list[PilotMeasurement] = []

    for iteration in range(1, args.runs + 1):
        for scenario, filename, raw_pdf in scenarios:
            print(f"Запуск {iteration}/{args.runs}: {scenario}")
            row = run_deep_pipeline(
                raw_pdf,
                filename,
                scenario=scenario,
                iteration=iteration,
            )
            rows.append(row)

            print(
                "  total={:.3f} s | parse={:.3f} s | deep_nlp={:.3f} s | "
                "fragments={}/{} | status={} | decision={}".format(
                    row.total_ms / 1000.0,
                    row.parse_ms / 1000.0,
                    row.deep_nlp_ms / 1000.0,
                    row.selected_fragment_count,
                    row.candidate_fragment_count,
                    row.status,
                    row.decision,
                )
            )

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    csv_path = RESULTS_DIR / "t7_deep_pilot_measurements.csv"
    json_path = RESULTS_DIR / "t7_deep_pilot_summary.json"

    write_csv(csv_path, rows)

    metadata: dict[str, Any] = {
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "purpose": (
            "Pilot only: estimate Deep latency before fixing the number "
            "of repetitions for the formal T7.1B benchmark."
        ),
        "pilot_runs_per_scenario": args.runs,
        "global_warmup_runs": 1,
        "timer": "time.perf_counter_ns",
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
        "measurements": [asdict(row) for row in rows],
    }

    json_path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    print("\nПилот завершён. Файлы:")
    print(f"  {csv_path.relative_to(PROJECT_ROOT)}")
    print(f"  {json_path.relative_to(PROJECT_ROOT)}")
    print(
        "\nПришлите t7_deep_pilot_summary.json. "
        "По фактическому времени мы ДО основного benchmark зафиксируем "
        "число повторений и затем уже посчитаем mean/median/min/max/P95."
    )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
