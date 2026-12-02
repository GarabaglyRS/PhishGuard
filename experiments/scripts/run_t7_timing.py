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
from email.message import EmailMessage
from pathlib import Path
from typing import Callable, Iterable, Any


# Скрипт должен лежать в:
# experiments/scripts/run_t7_timing.py
PROJECT_ROOT = Path(__file__).resolve().parents[2]
RESULTS_DIR = PROJECT_ROOT / "experiments" / "results"
TEST_FILES_DIR = PROJECT_ROOT / "test_files"

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.analyzers.email.analyzer import analyze_email
from app.analyzers.file.deep_document_nlp_service import analyze_document_with_deep_nlp
from app.analyzers.file.inspector import inspect_file
from app.analyzers.file.pdf_analyzer import analyze_pdf
from app.analyzers.file.pdf_parser import parse_pdf_content
from app.analyzers.text.analyzer import analyze_text


@dataclass(frozen=True)
class Scenario:
    component: str
    scenario: str
    runner: Callable[[], Any]


@dataclass
class Measurement:
    component: str
    scenario: str
    iteration: int
    elapsed_ms: float
    score: float | int | None
    risk_level: str | None
    analysis_status: str | None


TRUE_VALUES = {"true", "1", "yes", "on"}


def env_enabled(name: str, default: bool = False) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in TRUE_VALUES


def nearest_rank_percentile(values: list[float], percentile: float) -> float:
    """
    Эмпирический процентиль методом ближайшего ранга.

    После сортировки значений по возрастанию:
        rank = ceil(percentile * N)
        P = x[rank]

    В Python индекс начинается с нуля, поэтому используется rank - 1.
    """
    if not values:
        raise ValueError("Нельзя вычислить процентиль для пустого набора.")

    ordered = sorted(values)
    rank = max(1, math.ceil(percentile * len(ordered)))
    return ordered[rank - 1]


def summarize_values(values: list[float]) -> dict[str, float | int]:
    if not values:
        raise ValueError("Нет измерений для расчёта статистики.")

    mean = statistics.fmean(values)
    stdev = statistics.stdev(values) if len(values) > 1 else 0.0
    cv_percent = (stdev / mean * 100.0) if mean > 0 else 0.0

    return {
        "n": len(values),
        "mean_ms": round(mean, 3),
        "median_ms": round(statistics.median(values), 3),
        "min_ms": round(min(values), 3),
        "max_ms": round(max(values), 3),
        "p95_ms": round(nearest_rank_percentile(values, 0.95), 3),
        "stdev_ms": round(stdev, 3),
        "cv_percent": round(cv_percent, 2),
    }


def build_benign_email() -> bytes:
    message = EmailMessage()
    message["Subject"] = "Плановая встреча по проекту"
    message["From"] = "ivan@company.ru"
    message["To"] = "user@company.ru"
    message["Reply-To"] = "ivan@company.ru"
    message.set_content(
        "Здравствуйте. Напоминаю, что встреча по проекту "
        "состоится завтра в 11:00. Документы обсудим на встрече."
    )
    return message.as_bytes()


def build_phishing_email() -> bytes:
    message = EmailMessage()
    message["Subject"] = "Срочно подтвердите учётную запись"
    message["From"] = "security@company.ru"
    message["To"] = "user@company.ru"
    message["Authentication-Results"] = (
        "mx.company.ru; "
        "spf=fail smtp.mailfrom=example.com; "
        "dkim=fail header.d=example.com; "
        "dmarc=fail header.from=example.com"
    )
    message.set_content(
        "Срочно! Ваша учётная запись будет заблокирована. "
        "Немедленно сообщите код из СМС службе безопасности. "
        "Не обсуждайте этот запрос с коллегами."
    )
    return message.as_bytes()


def build_email_with_pdf(pdf_bytes: bytes) -> bytes:
    message = EmailMessage()
    message["Subject"] = "Материалы к рабочей встрече"
    message["From"] = "colleague@company.ru"
    message["To"] = "user@company.ru"
    message.set_content(
        "Здравствуйте. Во вложении материалы к рабочей встрече."
    )
    message.add_attachment(
        pdf_bytes,
        maintype="application",
        subtype="pdf",
        filename="materials.pdf",
    )
    return message.as_bytes()


def extract_status(result: Any) -> str | None:
    # TextAnalysisResult
    nlp_analysis = getattr(result, "nlp_analysis", None)
    if nlp_analysis is not None:
        return getattr(nlp_analysis, "status", None)

    # EmailAnalysisResult
    text_analysis = getattr(result, "text_analysis", None)
    if text_analysis is not None:
        nested_nlp = getattr(text_analysis, "nlp_analysis", None)
        if nested_nlp is not None:
            return getattr(nested_nlp, "status", None)

    # PdfAnalysisResult
    text_analysis = getattr(result, "text_analysis", None)
    if text_analysis is not None:
        nested_nlp = getattr(text_analysis, "nlp_analysis", None)
        if nested_nlp is not None:
            return getattr(nested_nlp, "status", None)

    # DeepDocumentNlpResult
    return getattr(result, "status", None)


def extract_score(result: Any) -> float | int | None:
    if hasattr(result, "score"):
        return getattr(result, "score")
    if hasattr(result, "risk_score"):
        return getattr(result, "risk_score")
    return None


def extract_risk_level(result: Any) -> str | None:
    value = getattr(result, "risk_level", None)
    if value is not None:
        return str(value)
    decision = getattr(result, "decision", None)
    if decision is not None:
        return str(decision)
    return None


def load_test_pdfs() -> tuple[bytes, bytes]:
    small_path = TEST_FILES_DIR / "small.pdf"
    document19_path = TEST_FILES_DIR / "document19.pdf"

    missing = [
        str(path)
        for path in (small_path, document19_path)
        if not path.exists()
    ]
    if missing:
        raise FileNotFoundError(
            "Не найдены обязательные тестовые PDF: " + ", ".join(missing)
        )

    return small_path.read_bytes(), document19_path.read_bytes()


def build_fast_scenarios() -> list[Scenario]:
    small_pdf, document19_pdf = load_test_pdfs()

    benign_text = (
        "Здравствуйте. Напоминаю, что встреча по проекту состоится "
        "завтра в 11:00. После встречи отправлю протокол обсуждения."
    )

    phishing_text = (
        "Срочно! Ваша учётная запись будет заблокирована. "
        "Немедленно сообщите пароль и код из СМС службе безопасности. "
        "Не обсуждайте этот запрос с коллегами."
    )

    longer_legitimate_text = " ".join(
        [
            "Коллеги, направляю рабочее описание проекта. "
            "Просьба проверить сроки, распределение задач и замечания "
            "к следующей плановой встрече."
        ]
        * 10
    )

    benign_eml = build_benign_email()
    phishing_eml = build_phishing_email()
    pdf_eml = build_email_with_pdf(small_pdf)

    return [
        Scenario(
            component="text_fast",
            scenario="legitimate_short",
            runner=lambda: analyze_text(benign_text),
        ),
        Scenario(
            component="text_fast",
            scenario="phishing_social_engineering",
            runner=lambda: analyze_text(phishing_text),
        ),
        Scenario(
            component="text_fast",
            scenario="legitimate_longer",
            runner=lambda: analyze_text(longer_legitimate_text),
        ),
        Scenario(
            component="eml",
            scenario="legitimate_without_attachment",
            runner=lambda: analyze_email(benign_eml),
        ),
        Scenario(
            component="eml",
            scenario="phishing_without_attachment",
            runner=lambda: analyze_email(phishing_eml),
        ),
        Scenario(
            component="eml",
            scenario="legitimate_with_pdf_attachment",
            runner=lambda: analyze_email(pdf_eml),
        ),
        Scenario(
            component="pdf_fast",
            scenario="small_pdf_1_page",
            runner=lambda: analyze_pdf(
                raw_pdf=small_pdf,
                filename="small.pdf",
            ),
        ),
        Scenario(
            component="pdf_fast",
            scenario="document19_pdf_19_pages",
            runner=lambda: analyze_pdf(
                raw_pdf=document19_pdf,
                filename="document19.pdf",
            ),
        ),
    ]


def run_full_pdf_deep(raw_pdf: bytes, filename: str):
    inspection = inspect_file(raw_file=raw_pdf, filename=filename)
    if inspection.detected_type != "pdf":
        raise ValueError(f"{filename}: файл не распознан как PDF.")

    parsed = parse_pdf_content(raw_pdf)
    return analyze_document_with_deep_nlp(parsed.extracted_text)


def build_deep_scenarios() -> list[Scenario]:
    small_pdf, document19_pdf = load_test_pdfs()

    return [
        Scenario(
            component="pdf_deep",
            scenario="small_pdf_1_page",
            runner=lambda: run_full_pdf_deep(small_pdf, "small.pdf"),
        ),
        Scenario(
            component="pdf_deep",
            scenario="document19_pdf_19_pages",
            runner=lambda: run_full_pdf_deep(document19_pdf, "document19.pdf"),
        ),
    ]


def validate_environment(mode: str) -> None:
    errors: list[str] = []

    if mode in {"fast", "all"}:
        if not env_enabled("TEXT_NLP_ENABLED"):
            errors.append("TEXT_NLP_ENABLED должен быть true")
        if not env_enabled("DOCUMENT_NLP_ENABLED"):
            errors.append("DOCUMENT_NLP_ENABLED должен быть true")

    if mode in {"deep", "all"}:
        if not env_enabled("TEXT_NLP_ENABLED"):
            errors.append("TEXT_NLP_ENABLED должен быть true")
        if not env_enabled("DEEP_DOCUMENT_NLP_ENABLED"):
            errors.append("DEEP_DOCUMENT_NLP_ENABLED должен быть true")

    if errors:
        joined = "\n - ".join(errors)
        raise RuntimeError(
            "Эксперимент остановлен: аналитические модели отключены.\n"
            "Проверьте .env проекта. Требования:\n - " + joined
        )


def warm_up(scenarios: Iterable[Scenario], warmup_runs: int) -> None:
    print(f"\nРазогрев моделей: {warmup_runs} прогонов на сценарий.")
    print("Эти прогоны НЕ входят в итоговую статистику.\n")

    for scenario in scenarios:
        last_result = None
        for _ in range(warmup_runs):
            last_result = scenario.runner()

        status = extract_status(last_result)
        if status not in {None, "available"}:
            raise RuntimeError(
                f"{scenario.component}/{scenario.scenario}: "
                f"аналитический компонент вернул status={status!r}. "
                "Такой прогон нельзя использовать для штатного timing benchmark."
            )

        print(
            f"  OK: {scenario.component:10s} | "
            f"{scenario.scenario:32s} | status={status or 'n/a'}"
        )


def measure(scenarios: list[Scenario], runs: int) -> list[Measurement]:
    rows: list[Measurement] = []

    print(f"\nИзмеряемые прогоны: {runs} на каждый сценарий.\n")

    # Итерация идёт внешним циклом, чтобы разные сценарии были распределены
    # по всему времени эксперимента, а не выполнялись одной длинной серией.
    for iteration in range(1, runs + 1):
        for scenario in scenarios:
            started_ns = time.perf_counter_ns()
            result = scenario.runner()
            finished_ns = time.perf_counter_ns()

            elapsed_ms = (finished_ns - started_ns) / 1_000_000.0

            status = extract_status(result)
            if status not in {None, "available"}:
                raise RuntimeError(
                    f"{scenario.component}/{scenario.scenario}, "
                    f"итерация {iteration}: status={status!r}. "
                    "Эксперимент остановлен, чтобы не смешивать штатные "
                    "и деградированные режимы."
                )

            rows.append(
                Measurement(
                    component=scenario.component,
                    scenario=scenario.scenario,
                    iteration=iteration,
                    elapsed_ms=elapsed_ms,
                    score=extract_score(result),
                    risk_level=extract_risk_level(result),
                    analysis_status=status,
                )
            )

        print(f"  Завершена итерация {iteration}/{runs}")

    return rows


def build_summary(rows: list[Measurement]) -> list[dict[str, Any]]:
    summary: list[dict[str, Any]] = []

    scenario_groups: dict[tuple[str, str], list[float]] = {}
    component_groups: dict[str, list[float]] = {}

    for row in rows:
        scenario_groups.setdefault(
            (row.component, row.scenario), []
        ).append(row.elapsed_ms)
        component_groups.setdefault(row.component, []).append(row.elapsed_ms)

    for (component, scenario), values in sorted(scenario_groups.items()):
        summary.append(
            {
                "scope": "scenario",
                "component": component,
                "scenario": scenario,
                **summarize_values(values),
            }
        )

    for component, values in sorted(component_groups.items()):
        summary.append(
            {
                "scope": "component_equal_scenario_aggregate",
                "component": component,
                "scenario": "ALL_EQUAL_WEIGHT",
                **summarize_values(values),
            }
        )

    return summary


def collect_metadata(mode: str, runs: int, warmup_runs: int) -> dict[str, Any]:
    metadata: dict[str, Any] = {
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "mode": mode,
        "runs_per_scenario": runs,
        "warmup_runs_per_scenario": warmup_runs,
        "timer": "time.perf_counter_ns",
        "p95_method": "nearest-rank: x_(ceil(0.95*N)) after ascending sort",
        "python_version": platform.python_version(),
        "platform": platform.platform(),
        "processor": platform.processor(),
        "logical_cpu_count": os.cpu_count(),
        "environment": {
            "TEXT_NLP_ENABLED": os.getenv("TEXT_NLP_ENABLED"),
            "DOCUMENT_NLP_ENABLED": os.getenv("DOCUMENT_NLP_ENABLED"),
            "DEEP_DOCUMENT_NLP_ENABLED": os.getenv("DEEP_DOCUMENT_NLP_ENABLED"),
            "GOOGLE_SAFE_BROWSING_ENABLED": os.getenv("GOOGLE_SAFE_BROWSING_ENABLED"),
            "TEXT_NLP_MODEL": os.getenv("TEXT_NLP_MODEL"),
            "DOCUMENT_NLP_MODEL": os.getenv("DOCUMENT_NLP_MODEL"),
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

    return metadata


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    if not rows:
        return

    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def write_markdown(
    path: Path,
    metadata: dict[str, Any],
    summary: list[dict[str, Any]],
) -> None:
    lines = [
        "# T7.1 Timing benchmark",
        "",
        f"Mode: `{metadata['mode']}`",
        f"Measured runs per scenario: `{metadata['runs_per_scenario']}`",
        f"Warm-up runs per scenario: `{metadata['warmup_runs_per_scenario']}` (excluded)",
        "",
        "P95 is calculated by the empirical nearest-rank method: "
        "after ascending sorting, P95 = x_(ceil(0.95*N)).",
        "",
        "## Results",
        "",
        "| scope | component | scenario | N | mean ms | median ms | min ms | max ms | P95 ms | stdev ms | CV % |",
        "|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]

    for row in summary:
        lines.append(
            "| {scope} | {component} | {scenario} | {n} | {mean_ms} | "
            "{median_ms} | {min_ms} | {max_ms} | {p95_ms} | "
            "{stdev_ms} | {cv_percent} |".format(**row)
        )

    lines.extend(
        [
            "",
            "## Interpretation note",
            "",
            "The component aggregate is an equal-scenario benchmark aggregate. "
            "It must not be interpreted as the average latency of a real corporate stream "
            "unless the real stream has the same scenario distribution.",
            "",
        ]
    )

    path.write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "T7.1: воспроизводимое измерение времени аналитических компонентов."
        )
    )
    parser.add_argument(
        "--mode",
        choices=("fast", "deep", "all"),
        default="fast",
        help="fast = Text/EML/PDF Fast; deep = PDF Deep; all = всё вместе",
    )
    parser.add_argument(
        "--runs",
        type=int,
        default=30,
        help="Число измеряемых прогонов каждого сценария (по умолчанию 30)",
    )
    parser.add_argument(
        "--warmup",
        type=int,
        default=3,
        help="Число разогревочных прогонов каждого сценария (по умолчанию 3)",
    )
    args = parser.parse_args()

    if args.runs < 20:
        raise ValueError(
            "Для P95 методом ближайшего ранга используйте не менее 20 "
            "измеряемых прогонов на сценарий. Рекомендуемое значение: 30."
        )
    if args.warmup < 1:
        raise ValueError("Нужен хотя бы один разогревочный прогон.")

    validate_environment(args.mode)

    scenarios: list[Scenario] = []
    if args.mode in {"fast", "all"}:
        scenarios.extend(build_fast_scenarios())
    if args.mode in {"deep", "all"}:
        scenarios.extend(build_deep_scenarios())

    metadata = collect_metadata(args.mode, args.runs, args.warmup)

    print("T7.1 — измерение времени аналитических компонентов")
    print(f"Project root: {PROJECT_ROOT}")
    print(f"Mode: {args.mode}")
    print(f"Scenarios: {len(scenarios)}")

    warm_up(scenarios, args.warmup)
    rows = measure(scenarios, args.runs)
    summary = build_summary(rows)

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    prefix = f"t7_timing_{args.mode}"

    raw_csv = RESULTS_DIR / f"{prefix}_measurements.csv"
    summary_csv = RESULTS_DIR / f"{prefix}_summary.csv"
    summary_json = RESULTS_DIR / f"{prefix}_summary.json"
    summary_md = RESULTS_DIR / f"{prefix}_summary.md"

    write_csv(raw_csv, [asdict(row) for row in rows])
    write_csv(summary_csv, summary)

    summary_json.write_text(
        json.dumps(
            {
                "metadata": metadata,
                "summary": summary,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    write_markdown(summary_md, metadata, summary)

    print("\nГотово. Результаты сохранены:")
    for path in (raw_csv, summary_csv, summary_json, summary_md):
        print(f"  {path.relative_to(PROJECT_ROOT)}")

    print("\nКраткая сводка:")
    for row in summary:
        if row["scope"] == "component_equal_scenario_aggregate":
            print(
                f"  {row['component']:10s}: "
                f"mean={row['mean_ms']} ms, "
                f"median={row['median_ms']} ms, "
                f"P95={row['p95_ms']} ms, "
                f"N={row['n']}"
            )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
