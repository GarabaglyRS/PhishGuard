from __future__ import annotations

import csv
import json
import sys
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[2]
FIXTURES_DIR = PROJECT_ROOT / "collector_stub" / "fixtures" / "messenger"
RESULTS_DIR = PROJECT_ROOT / "experiments" / "results"

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.intake.schemas import NormalizedMessengerEvent, parse_normalized_event
from app.services.messenger_routing_service import evaluate_messenger_routing
from collector_stub.events import build_messenger_event


# Контролируемая разметка существующих demo fixtures.
# phishing — сценарий явно моделирует фишинговое сообщение.
# legitimate — сценарий моделирует нормальное/служебное сообщение либо
# специально созданный benign PDF-сценарий для проверки pipeline.
LABELS = {
    "auto_deep_decision_pdf.json": "legitimate",
    "auto_deep_medium_pdf.json": "legitimate",
    "compromised_colleague.json": "phishing",
    "decision_messenger_high.json": "phishing",
    "decision_messenger_low.json": "legitimate",
    "decision_messenger_medium.json": "legitimate",
    "decision_messenger_pdf.json": "legitimate",
    "decision_text_high.json": "phishing",
    "decision_text_low.json": "legitimate",
    "decision_text_medium.json": "legitimate",
    "first_contact.json": "legitimate",
    "known_colleague_attachment.json": "legitimate",
    "normal_colleague.json": "legitimate",
}

THRESHOLDS = [20, 25, 30, 35, 40]


def load_event(filename: str) -> NormalizedMessengerEvent:
    raw = build_messenger_event(
        fixture_path=FIXTURES_DIR / filename,
    )
    event = parse_normalized_event(raw)
    if not isinstance(event, NormalizedMessengerEvent):
        raise TypeError(f"{filename}: expected NormalizedMessengerEvent")
    return event


def calculate_metrics(rows: list[dict[str, Any]], threshold: int) -> dict[str, Any]:
    n_all = len(rows)
    n_filtered = sum(row["routing_score"] < threshold for row in rows)
    n_analysis = n_all - n_filtered

    phishing_rows = [row for row in rows if row["label"] == "phishing"]
    legitimate_rows = [row for row in rows if row["label"] == "legitimate"]

    n_phishing = len(phishing_rows)
    n_phishing_analysis = sum(
        row["routing_score"] >= threshold for row in phishing_rows
    )
    n_phishing_filtered = n_phishing - n_phishing_analysis

    n_legitimate = len(legitimate_rows)
    n_legitimate_filtered = sum(
        row["routing_score"] < threshold for row in legitimate_rows
    )

    e_compute = n_filtered / n_all * 100.0 if n_all else 0.0
    routing_recall = (
        n_phishing_analysis / n_phishing * 100.0
        if n_phishing
        else 0.0
    )
    routing_fnr = (
        n_phishing_filtered / n_phishing * 100.0
        if n_phishing
        else 0.0
    )
    legitimate_filter_rate = (
        n_legitimate_filtered / n_legitimate * 100.0
        if n_legitimate
        else 0.0
    )

    return {
        "threshold": threshold,
        "n_all": n_all,
        "n_filtered": n_filtered,
        "n_analysis_required": n_analysis,
        "e_compute_percent": round(e_compute, 2),
        "n_phishing": n_phishing,
        "n_phishing_analysis_required": n_phishing_analysis,
        "n_phishing_filtered": n_phishing_filtered,
        "routing_recall_percent": round(routing_recall, 2),
        "routing_fnr_percent": round(routing_fnr, 2),
        "n_legitimate": n_legitimate,
        "n_legitimate_filtered": n_legitimate_filtered,
        "legitimate_filter_rate_percent": round(legitimate_filter_rate, 2),
    }


def main() -> int:
    missing = [
        filename
        for filename in LABELS
        if not (FIXTURES_DIR / filename).exists()
    ]
    if missing:
        raise FileNotFoundError(
            "Missing fixtures: " + ", ".join(missing)
        )

    rows: list[dict[str, Any]] = []

    for filename, label in LABELS.items():
        event = load_event(filename)
        result = evaluate_messenger_routing(event)

        rows.append({
            "fixture": filename,
            "label": label,
            "routing_score": result.score,
            "current_status": result.routing_status,
            "current_requires_full_analysis": result.requires_full_analysis,
            "reasons": [reason.code for reason in result.reasons],
        })

    sweep = [
        calculate_metrics(rows, threshold)
        for threshold in THRESHOLDS
    ]

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    scores_csv = RESULTS_DIR / "t7_routing_labeled_fixture_scores.csv"
    summary_csv = RESULTS_DIR / "t7_routing_threshold_validation.csv"
    summary_json = RESULTS_DIR / "t7_routing_threshold_validation.json"

    with scores_csv.open("w", encoding="utf-8-sig", newline="") as f:
        fieldnames = [
            "fixture",
            "label",
            "routing_score",
            "current_status",
            "current_requires_full_analysis",
            "reasons",
        ]
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            out = dict(row)
            out["reasons"] = ";".join(row["reasons"])
            writer.writerow(out)

    with summary_csv.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(sweep[0].keys()))
        writer.writeheader()
        writer.writerows(sweep)

    payload = {
        "dataset": {
            "type": "controlled_labeled_demo_fixtures",
            "n_all": len(rows),
            "n_phishing": sum(row["label"] == "phishing" for row in rows),
            "n_legitimate": sum(row["label"] == "legitimate" for row in rows),
            "limitation": (
                "Controlled demo fixtures, not a prevalence-representative "
                "corporate traffic sample."
            ),
        },
        "threshold_sweep": sweep,
        "fixture_scores": rows,
        "selection_rule": (
            "Prefer the largest E_compute only among thresholds that preserve "
            "RoutingRecall=100% on this controlled labeled set."
        ),
    }

    summary_json.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    print("T7.2 — controlled labeled Routing validation\n")
    for row in sweep:
        print(
            "threshold={threshold}: filtered={n_filtered}/{n_all}, "
            "E_compute={e_compute_percent:.2f}%, "
            "RoutingRecall={routing_recall_percent:.2f}%, "
            "RoutingFNR={routing_fnr_percent:.2f}%, "
            "legitimate filtered={legitimate_filter_rate_percent:.2f}%".format(
                **row
            )
        )

    candidates = [
        row
        for row in sweep
        if row["routing_recall_percent"] == 100.0
    ]
    best = max(candidates, key=lambda row: row["e_compute_percent"])

    print("\nBest controlled candidate with RoutingRecall=100%:")
    print(json.dumps(best, ensure_ascii=False, indent=2))

    print("\nSaved:")
    print(f"  {scores_csv.relative_to(PROJECT_ROOT)}")
    print(f"  {summary_csv.relative_to(PROJECT_ROOT)}")
    print(f"  {summary_json.relative_to(PROJECT_ROOT)}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
