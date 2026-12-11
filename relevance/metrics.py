from collections import Counter
from statistics import median

from relevance.schema import Label

LABELS = tuple(Label)


def divide(a: float, b: float) -> float:
    return a / b if b else 0.0


def metrics(rows: list[dict]) -> dict:
    matrix = {label: dict.fromkeys((*LABELS, "unclassified"), 0) for label in LABELS}
    for row in rows:
        matrix[row["gold"]][row["prediction"] or "unclassified"] += 1
    actual = Counter(row["gold"] for row in rows)
    predicted = Counter(row["prediction"] for row in rows)
    correct = sum(matrix[label][label] for label in LABELS)
    summary = {}
    for label in LABELS:
        precision = divide(matrix[label][label], predicted[label])
        recall = divide(matrix[label][label], actual[label])
        summary[label] = {
            "precision": precision,
            "recall": recall,
            "support": actual[label],
            "f1": divide(2 * precision * recall, precision + recall),
        }
    n = len(rows)
    accuracy = divide(correct, n)
    chance = divide(sum(actual[label] * predicted[label] for label in LABELS), n * n)
    scored = [row for row in rows if row["confidence"] is not None]
    bins = []
    for index in range(10):
        group = [row for row in scored if min(9, int(row["confidence"] * 10)) == index]
        if group:
            bins.append(
                {
                    "n": len(group),
                    "confidence": sum(row["confidence"] for row in group) / len(group),
                    "accuracy": sum(row["raw_prediction"] == row["gold"] for row in group)
                    / len(group),
                }
            )
    risk = []
    for threshold in sorted({0.0, 1.0, *(row["confidence"] for row in scored)}):
        retained = [row for row in scored if row["confidence"] >= threshold]
        risk.append(
            {
                "threshold": threshold,
                "coverage": divide(len(retained), n),
                "risk": (
                    sum(row["raw_prediction"] != row["gold"] for row in retained) / len(retained)
                )
                if retained
                else None,
            }
        )
    latencies = sorted(row["latency_ms"] for row in rows)
    attempts = sum(row["attempts"] for row in rows)
    covered = n - predicted[None]
    return {
        "n": n,
        "accuracy": accuracy,
        "coverage": divide(covered, n),
        "selective_accuracy": correct / covered if covered else None,
        "macro_f1": sum(item["f1"] for item in summary.values()) / len(LABELS),
        "weighted_f1": divide(sum(item["f1"] * item["support"] for item in summary.values()), n),
        "kappa": (accuracy - chance) / (1 - chance) if n and chance < 1 else None,
        "per_class": summary,
        "confusion_matrix": matrix,
        "invalid_output_rate": sum(row["invalid_outputs"] for row in rows) / attempts
        if attempts
        else None,
        "failure_rate": divide(
            sum(row["status"] in {"invalid_output", "backend_error"} for row in rows), n
        ),
        "latency_p50_ms": median(latencies) if n else None,
        "latency_p95_ms": latencies[-(-95 * n // 100) - 1] if n else None,
        "cache_hits": sum(row["cached"] for row in rows),
        "cost_usd": sum(row["cost_usd"] for row in rows)
        if all(row["cost_usd"] is not None for row in rows)
        else None,
        "calibration": bins,
        "coverage_risk": risk,
        "ece": divide(
            sum(item["n"] * abs(item["confidence"] - item["accuracy"]) for item in bins),
            len(scored),
        )
        if scored
        else None,
    }
