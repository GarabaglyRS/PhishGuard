from __future__ import annotations

import csv
import json
import math
import statistics
import sys
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[2]
RESULTS_DIR = PROJECT_ROOT / "experiments" / "results"
MESSENGER_FIXTURES_DIR = PROJECT_ROOT / "collector_stub" / "fixtures" / "messenger"

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.intake.schemas import NormalizedMessengerEvent, parse_normalized_event
from app.services.messenger_routing_service import evaluate_messenger_routing
from app.services.risk_engine import calculate_combined_url_risk
from collector_stub.events import build_messenger_event


T_REF_SECONDS = 1800.0
SCREENING_THRESHOLD = 25


def percent(value: float) -> float:
    return round(value * 100.0, 2)


def load_timing_summary() -> dict[str, Any]:
    path = RESULTS_DIR / "t7_event_timing_summary.json"
    if not path.exists():
        raise FileNotFoundError(path)
    return json.loads(path.read_text(encoding="utf-8"))


def calculate_time_effect() -> dict[str, Any]:
    payload = load_timing_summary()
    rows = payload["summary"]

    full_analysis_rows = [
        row for row in rows
        if row["scenario"] in {
            "messenger_first_contact_analysis",
            "messenger_high_analysis",
            "email_legitimate_no_attachment",
        }
    ]

    scenario_results = []
    for row in rows:
        t_seconds = float(row["mean_ms"]) / 1000.0
        e_time = (T_REF_SECONDS - t_seconds) / T_REF_SECONDS * 100.0
        scenario_results.append({
            "scenario": row["scenario"],
            "t_initial_seconds": round(t_seconds, 6),
            "e_time_percent": round(e_time, 4),
            "terminal_outcome": row["terminal_outcome"],
        })

    mean_full = statistics.fmean(
        float(row["mean_ms"]) / 1000.0
        for row in full_analysis_rows
    )
    aggregate_effect = (
        (T_REF_SECONDS - mean_full)
        / T_REF_SECONDS
        * 100.0
    )

    return {
        "reference_seconds": T_REF_SECONDS,
        "scenario_results": scenario_results,
        "full_analysis_controlled_mean_seconds": round(mean_full, 6),
        "full_analysis_controlled_e_time_percent": round(aggregate_effect, 4),
        "note": (
            "Сравнение с 1800 с является сравнением с внешним верхним "
            "ориентиром ручного phishing triage, а не с измеренным "
            "baseline конкретной организации."
        ),
    }


def calculate_manual_effect() -> dict[str, Any]:
    payload = load_timing_summary()
    rows = payload["summary"]

    # Считаем уникальные контролируемые сценарии, а не 80 повторов:
    # повторы нужны для времени, а не для оценки структуры потока.
    n_all = len(rows)
    n_review = sum(
        row["terminal_outcome"] == "soc_review"
        for row in rows
    )
    n_auto = n_all - n_review

    review_rate = n_review / n_all if n_all else 0.0
    auto_coverage = n_auto / n_all if n_all else 0.0
    e_manual = (n_all - n_review) / n_all if n_all else 0.0

    return {
        "basis": "4 unique controlled end-to-end scenarios",
        "n_all": n_all,
        "n_review": n_review,
        "n_auto": n_auto,
        "review_rate_percent": percent(review_rate),
        "auto_coverage_percent": percent(auto_coverage),
        "e_manual_percent": percent(e_manual),
        "baseline_review_rate_percent": 100.0,
        "baseline_e_manual_percent": 0.0,
        "note": (
            "Это результат на равновесном контролируемом наборе сценариев, "
            "а не оценка долей событий в реальном корпоративном потоке."
        ),
    }


def build_event_from_fixture(path: Path) -> NormalizedMessengerEvent:
    data = build_messenger_event(fixture_path=path)
    event = parse_normalized_event(data)
    if not isinstance(event, NormalizedMessengerEvent):
        raise TypeError(f"{path.name}: ожидался Messenger event")
    return event


def calculate_compute_effect() -> dict[str, Any]:
    fixture_paths = sorted(MESSENGER_FIXTURES_DIR.glob("*.json"))
    if not fixture_paths:
        raise RuntimeError("Messenger fixtures not found")

    events = []
    for path in fixture_paths:
        event = build_event_from_fixture(path)
        result = evaluate_messenger_routing(event)
        events.append({
            "fixture": path.name,
            "routing_score": result.score,
        })

    thresholds = [20, 25, 30, 35, 40]
    sweep = []
    for threshold in thresholds:
        n_all = len(events)
        n_filtered = sum(
            item["routing_score"] < threshold
            for item in events
        )
        n_analysis = n_all - n_filtered
        e_compute = n_filtered / n_all if n_all else 0.0

        sweep.append({
            "threshold": threshold,
            "n_all": n_all,
            "n_filtered": n_filtered,
            "n_analysis_required": n_analysis,
            "e_compute_percent": percent(e_compute),
        })

    current = next(row for row in sweep if row["threshold"] == 30)

    return {
        "basis": "all existing Messenger demo fixtures",
        "current_threshold": 30,
        "current_result": current,
        "threshold_sweep": sweep,
        "fixture_scores": events,
        "note": (
            "E_compute здесь означает долю предотвращённых полных запусков. "
            "Набор demo fixtures специально насыщен ветвями analysis_required, "
            "поэтому результат не следует выдавать за долю реального потока."
        ),
    }


def clamp_score(value: float) -> int:
    return max(0, min(round(value), 100))


def calculate_url_resilience() -> dict[str, Any]:
    path = RESULTS_DIR / "url_final_test_predictions.csv"
    if not path.exists():
        raise FileNotFoundError(path)

    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))

    trust_values = {
        float(row["candidate_trust_adjustment"] or 0)
        for row in rows
    }
    if any(value != 0.0 for value in trust_values):
        raise RuntimeError(
            "В final predictions найден ненулевой trust adjustment. "
            "Для точной off-line деградации нужен дополнительный пересчёт trust."
        )

    def score(row: dict[str, str], *, use_ml: bool, use_ti: bool) -> int:
        heuristic_score = int(float(row["heuristic_score"]))

        ml_probability = (
            float(row["candidate_ml_probability"])
            if use_ml
            else None
        )
        ml_threshold = (
            float(row["candidate_ml_threshold"])
            if use_ml
            else None
        )

        ti_score = None
        if (
            use_ti
            and row["ti_matched"] == "True"
            and row["ti_risk_score"] != ""
        ):
            ti_score = int(float(row["ti_risk_score"]))

        return calculate_combined_url_risk(
            heuristic_score=heuristic_score,
            ml_probability=ml_probability,
            ml_threshold=ml_threshold,
            threat_intelligence_score=ti_score,
        )

    def confusion(*, use_ml: bool, use_ti: bool) -> dict[str, Any]:
        tp = tn = fp = fn = 0

        for row in rows:
            truth = row["true_label"] == "phishing"
            prediction = score(
                row,
                use_ml=use_ml,
                use_ti=use_ti,
            ) >= SCREENING_THRESHOLD

            if truth and prediction:
                tp += 1
            elif truth and not prediction:
                fn += 1
            elif not truth and prediction:
                fp += 1
            else:
                tn += 1

        recall = tp / (tp + fn) if tp + fn else 0.0
        precision = tp / (tp + fp) if tp + fp else 0.0
        fpr = fp / (fp + tn) if fp + tn else 0.0
        f1 = (
            2 * precision * recall / (precision + recall)
            if precision + recall
            else 0.0
        )

        return {
            "tp": tp, "tn": tn, "fp": fp, "fn": fn,
            "recall_percent": percent(recall),
            "precision_percent": percent(precision),
            "fpr_percent": percent(fpr),
            "f1_percent": percent(f1),
            "_recall_raw": recall,
        }

    normal = confusion(use_ml=True, use_ti=True)
    ml_off = confusion(use_ml=False, use_ti=True)
    ti_off = confusion(use_ml=True, use_ti=False)

    normal_recall = normal["_recall_raw"]

    scenarios = []
    for name, result in [
        ("normal", normal),
        ("ml_off", ml_off),
        ("ti_off", ti_off),
    ]:
        recall = result["_recall_raw"]
        delta_pp = (normal_recall - recall) * 100.0
        k_res = (
            recall / normal_recall * 100.0
            if normal_recall
            else 0.0
        )
        clean = {
            key: value
            for key, value in result.items()
            if key != "_recall_raw"
        }
        clean.update({
            "scenario": name,
            "delta_recall_pp": round(delta_pp, 2),
            "k_res_percent": round(k_res, 2),
        })
        scenarios.append(clean)

    single_failure_rows = [
        row for row in scenarios
        if row["scenario"] in {"ml_off", "ti_off"}
    ]
    k_res_min = min(
        row["k_res_percent"]
        for row in single_failure_rows
    )

    return {
        "basis": "600-URL frozen final test; offline recomputation from saved component telemetry",
        "screening_threshold": SCREENING_THRESHOLD,
        "scenarios": scenarios,
        "k_res_min_percent_among_tested_single_failures": k_res_min,
        "note": (
            "Это количественная устойчивость URL-анализатора к одиночному "
            "отказу ML или Threat Intelligence. NLP/Deep сюда не входят."
        ),
    }


def main() -> int:
    output = {
        "metric_1_time_effect": calculate_time_effect(),
        "metric_2_manual_workload": calculate_manual_effect(),
        "metric_3_compute_saving": calculate_compute_effect(),
        "metric_4_resilience": calculate_url_resilience(),
    }

    out_path = RESULTS_DIR / "operational_metrics_current.json"
    out_path.write_text(
        json.dumps(output, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    print(json.dumps(output, ensure_ascii=False, indent=2))
    print(f"\nSaved: {out_path.relative_to(PROJECT_ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
