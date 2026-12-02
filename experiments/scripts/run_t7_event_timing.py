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
from copy import deepcopy
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool


# Положить файл в:
# experiments/scripts/run_t7_event_timing.py
PROJECT_ROOT = Path(__file__).resolve().parents[2]
RESULTS_DIR = PROJECT_ROOT / "experiments" / "results"
MESSENGER_FIXTURES = PROJECT_ROOT / "collector_stub" / "fixtures" / "messenger"
EMAIL_FIXTURES = PROJECT_ROOT / "collector_stub" / "fixtures" / "email"

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.db.base import Base
from app.db.models.security_event import SecurityEventRecord
from app.intake.schemas import (
    NormalizedEmailEvent,
    NormalizedMessengerEvent,
    parse_normalized_event,
)
from app.services.automatic_email_analysis_job_service import (
    prepare_automatic_email_analysis_job,
    run_automatic_email_analysis_job,
)
from app.services.automatic_messenger_analysis_job_service import (
    prepare_automatic_messenger_analysis_job,
    run_automatic_messenger_analysis_job,
)
from app.services.messenger_routing_service import apply_messenger_routing
from app.services.security_event_service import create_security_event
from collector_stub.events import build_email_event, build_messenger_event


@dataclass
class Measurement:
    scenario: str
    iteration: int
    channel: str
    routing_status: str | None
    routing_score: int | None
    fast_risk_score: int | None
    fast_risk_level: str | None
    decision: str | None
    terminal_outcome: str | None
    total_ms: float


def create_isolated_engine():
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    return engine


def nearest_rank_p95(values: list[float]) -> float:
    ordered = sorted(values)
    rank = math.ceil(0.95 * len(ordered))
    return ordered[rank - 1]


def summarize(values: list[float]) -> dict[str, float | int]:
    mean_value = statistics.fmean(values)
    stdev_value = statistics.stdev(values) if len(values) >= 2 else 0.0
    return {
        "n": len(values),
        "mean_ms": round(mean_value, 3),
        "median_ms": round(statistics.median(values), 3),
        "min_ms": round(min(values), 3),
        "max_ms": round(max(values), 3),
        "p95_ms": round(nearest_rank_p95(values), 3),
        "stdev_ms": round(stdev_value, 3),
        "cv_percent": round(
            (stdev_value / mean_value * 100.0) if mean_value else 0.0,
            2,
        ),
    }


def build_unique_messenger_event(filename: str) -> NormalizedMessengerEvent:
    data = build_messenger_event(
        fixture_path=MESSENGER_FIXTURES / filename,
    )
    data = deepcopy(data)
    data["event_id"] = str(uuid4())
    event = parse_normalized_event(data)
    if not isinstance(event, NormalizedMessengerEvent):
        raise TypeError("Ожидался NormalizedMessengerEvent.")
    return event


def build_unique_email_event(filename: str) -> NormalizedEmailEvent:
    data = build_email_event(
        fixture_path=EMAIL_FIXTURES / filename,
        corporate_domain="company.test",
    )
    data = deepcopy(data)
    data["event_id"] = str(uuid4())
    event = parse_normalized_event(data)
    if not isinstance(event, NormalizedEmailEvent):
        raise TypeError("Ожидался NormalizedEmailEvent.")
    return event


def email_artifact_payload(event: NormalizedEmailEvent) -> dict:
    artifact = next(a for a in event.artifacts if a.type == "eml")
    return {
        "artifact_id": str(artifact.artifact_id),
        "type": artifact.type,
        "ref": artifact.ref,
        "filename": artifact.filename,
        "content_type": artifact.content_type,
        "sha256": artifact.sha256,
        "size_bytes": artifact.size_bytes,
    }


def run_messenger_scenario(
    *,
    fixture: str,
    scenario: str,
    iteration: int,
) -> Measurement:
    event = build_unique_messenger_event(fixture)
    engine = create_isolated_engine()

    started = time.perf_counter_ns()

    with Session(bind=engine) as database:
        security_result = create_security_event(
            database=database,
            event=event,
        )
        security_event = security_result.record

        routing = apply_messenger_routing(
            database=database,
            security_event=security_event,
            event=event,
        )

        if routing.result.requires_full_analysis:
            raw_text = (event.payload.text or "").strip()
            preparation = prepare_automatic_messenger_analysis_job(
                database=database,
                security_event=security_event,
                event=event,
            )
            run_automatic_messenger_analysis_job(
                bind=engine,
                security_event_id=security_event.id,
                job_id=preparation.job_id,
                raw_text=raw_text,
            )

        database.expire_all()
        final_record = database.get(
            SecurityEventRecord,
            security_event.id,
        )
        if final_record is None:
            raise RuntimeError("SecurityEvent исчез после обработки.")

        finished = time.perf_counter_ns()

        terminal_outcome = (
            "filtered"
            if final_record.routing_status == "filtered"
            else final_record.decision
        )

        row = Measurement(
            scenario=scenario,
            iteration=iteration,
            channel="corporate_messenger",
            routing_status=final_record.routing_status,
            routing_score=final_record.routing_risk_score,
            fast_risk_score=final_record.fast_risk_score,
            fast_risk_level=final_record.fast_risk_level,
            decision=final_record.decision,
            terminal_outcome=terminal_outcome,
            total_ms=(finished - started) / 1_000_000.0,
        )

    engine.dispose()
    return row


def run_email_scenario(
    *,
    fixture: str,
    scenario: str,
    iteration: int,
) -> Measurement:
    event = build_unique_email_event(fixture)
    engine = create_isolated_engine()

    started = time.perf_counter_ns()

    with Session(bind=engine) as database:
        security_result = create_security_event(
            database=database,
            event=event,
        )
        security_event = security_result.record

        preparation = prepare_automatic_email_analysis_job(
            database=database,
            security_event=security_event,
            event=event,
        )

        run_automatic_email_analysis_job(
            bind=engine,
            security_event_id=security_event.id,
            job_id=preparation.job_id,
            artifact=email_artifact_payload(event),
        )

        database.expire_all()
        final_record = database.get(
            SecurityEventRecord,
            security_event.id,
        )
        if final_record is None:
            raise RuntimeError("SecurityEvent исчез после обработки.")

        finished = time.perf_counter_ns()

        row = Measurement(
            scenario=scenario,
            iteration=iteration,
            channel="email",
            routing_status=final_record.routing_status,
            routing_score=final_record.routing_risk_score,
            fast_risk_score=final_record.fast_risk_score,
            fast_risk_level=final_record.fast_risk_level,
            decision=final_record.decision,
            terminal_outcome=final_record.decision,
            total_ms=(finished - started) / 1_000_000.0,
        )

    engine.dispose()
    return row


SCENARIOS = [
    {
        "scenario": "messenger_filtered_normal",
        "channel": "messenger",
        "fixture": "normal_colleague.json",
    },
    {
        "scenario": "messenger_first_contact_analysis",
        "channel": "messenger",
        "fixture": "first_contact.json",
    },
    {
        "scenario": "messenger_high_analysis",
        "channel": "messenger",
        "fixture": "decision_text_high.json",
    },
    {
        "scenario": "email_legitimate_no_attachment",
        "channel": "email",
        "fixture": "legitimate_001.eml",
    },
]


def execute_scenario(config: dict[str, str], iteration: int) -> Measurement:
    if config["channel"] == "messenger":
        return run_messenger_scenario(
            fixture=config["fixture"],
            scenario=config["scenario"],
            iteration=iteration,
        )
    return run_email_scenario(
        fixture=config["fixture"],
        scenario=config["scenario"],
        iteration=iteration,
    )


def main() -> int:
    parser = argparse.ArgumentParser(
        description="T7.1C controlled automatic-event end-to-end timing benchmark."
    )
    parser.add_argument(
        "--runs",
        type=int,
        default=20,
        help="Зафиксировано: 20 измеряемых запусков каждого сценария.",
    )
    parser.add_argument(
        "--warmup",
        type=int,
        default=1,
        help="Зафиксировано: 1 разогревочный запуск каждого сценария.",
    )
    args = parser.parse_args()

    if args.runs != 20 or args.warmup != 1:
        raise ValueError(
            "Для T7.1C заранее зафиксированы 20 измеряемых запусков "
            "и 1 разогревочный запуск каждого сценария."
        )

    print("T7.1C — automatic event end-to-end timing")
    print("20 измерений + 1 разогрев каждого сценария.")
    print(
        "Для сценариев без optional Deep полное время до terminal outcome "
        "считается временем первичного автоматического решения.\n"
    )

    for config in SCENARIOS:
        print(f"Разогрев: {config['scenario']}")
        _ = execute_scenario(config, 0)

    rows: list[Measurement] = []

    for iteration in range(1, args.runs + 1):
        for config in SCENARIOS:
            print(f"Запуск {iteration}/{args.runs}: {config['scenario']}")
            row = execute_scenario(config, iteration)
            rows.append(row)
            print(
                "  {:.3f} s | routing={}({}) | fast={} {} | outcome={}".format(
                    row.total_ms / 1000.0,
                    row.routing_status,
                    row.routing_score,
                    row.fast_risk_score,
                    row.fast_risk_level,
                    row.terminal_outcome,
                )
            )

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    measurements_path = RESULTS_DIR / "t7_event_timing_measurements.csv"
    summary_csv_path = RESULTS_DIR / "t7_event_timing_summary.csv"
    summary_json_path = RESULTS_DIR / "t7_event_timing_summary.json"

    with measurements_path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(asdict(rows[0]).keys()))
        writer.writeheader()
        for row in rows:
            writer.writerow(asdict(row))

    summary_rows: list[dict[str, Any]] = []
    for config in SCENARIOS:
        scenario_rows = [
            row for row in rows if row.scenario == config["scenario"]
        ]
        values = [row.total_ms for row in scenario_rows]
        first = scenario_rows[0]
        summary_rows.append(
            {
                "scenario": config["scenario"],
                **summarize(values),
                "channel": first.channel,
                "routing_status": first.routing_status,
                "routing_score": first.routing_score,
                "fast_risk_score": first.fast_risk_score,
                "fast_risk_level": first.fast_risk_level,
                "decision": first.decision,
                "terminal_outcome": first.terminal_outcome,
            }
        )

    with summary_csv_path.open("w", encoding="utf-8-sig", newline="") as f:
        fieldnames = list(summary_rows[0].keys())
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(summary_rows)

    metadata: dict[str, Any] = {
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "stage": "T7.1C controlled automatic-event end-to-end timing",
        "runs_per_scenario": 20,
        "warmup_runs_per_scenario": 1,
        "timer": "time.perf_counter_ns",
        "p95_method": "nearest-rank",
        "reference_manual_triage_seconds": 1800,
        "reference_note": (
            "Microsoft 30-minute value is an external upper-oriented manual "
            "phishing-triage reference, not a directly equivalent process."
        ),
        "python_version": platform.python_version(),
        "platform": platform.platform(),
        "processor": platform.processor(),
        "logical_cpu_count": os.cpu_count(),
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

    summary_json_path.write_text(
        json.dumps(
            {"metadata": metadata, "summary": summary_rows},
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    print("\nT7.1C завершён. Файлы:")
    print(f"  {measurements_path.relative_to(PROJECT_ROOT)}")
    print(f"  {summary_csv_path.relative_to(PROJECT_ROOT)}")
    print(f"  {summary_json_path.relative_to(PROJECT_ROOT)}")
    print(
        "\nПришлите t7_event_timing_summary.json и "
        "t7_event_timing_summary.csv."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
