"""Paired query-cluster inference and development-only confidence calibration."""

from collections import defaultdict
from math import sqrt
from random import Random

from relevance.metrics import LABELS, divide


def scores(rows: list[dict]) -> tuple[float, float]:
    count = defaultdict(int)
    for row in rows:
        count[row["gold"], row["prediction"]] += 1
    accuracy = divide(sum(count[label, label] for label in LABELS), len(rows))
    f1 = [
        divide(
            2 * count[label, label],
            sum(count[label, pred] for pred in (*LABELS, None))
            + sum(count[gold, label] for gold in LABELS),
        )
        for label in LABELS
    ]
    return accuracy, sum(f1) / len(f1)


def paired_bootstrap(methods: dict[str, list[dict]], reps: int = 1000) -> dict:
    by_method = {name: {row["id"]: row for row in rows} for name, rows in methods.items()}
    reference = next(iter(by_method.values()))
    groups = defaultdict(list)
    for key, row in reference.items():
        groups[row["query_group"]].append(key)
    if not groups or reps < 40:
        raise ValueError("Bootstrap requires nonempty groups and at least 40 replicates.")
    for rows in by_method.values():
        if rows.keys() != reference.keys() or any(
            (row["gold"], row["query_group"])
            != (reference[key]["gold"], reference[key]["query_group"])
            for key, row in rows.items()
        ):
            raise ValueError("Paired methods must use identical IDs, gold labels and groups.")
    contrasts = [(name, None) for name in methods] + [
        (name, other)
        for name in methods
        for other in methods
        if name == "revised" and other != name
    ]
    samples = {contrast: [[], []] for contrast in contrasts}
    rng = Random(412)
    for _ in range(reps):
        take = [key for group in rng.choices(list(groups.values()), k=len(groups)) for key in group]
        trial = {name: scores([rows[key] for key in take]) for name, rows in by_method.items()}
        for name, other in contrasts:
            for index in range(2):
                value = trial[name][index] - (trial[other][index] if other else 0)
                samples[name, other][index].append(value)
    intervals = {}
    observed = {name: scores(rows) for name, rows in methods.items()}
    for (name, other), distributions in samples.items():
        key = f"{name} minus {other}" if other else name
        intervals[key] = {}
        for index, metric in enumerate(("accuracy", "macro_f1")):
            ordered = sorted(distributions[index])
            intervals[key][metric] = {
                "estimate": observed[name][index] - (observed[other][index] if other else 0),
                "interval": [ordered[int(0.025 * reps)], ordered[int(0.975 * reps)]],
            }
    return {"query_groups": len(groups), "replicates": reps, "intervals": intervals}


def confidence_bin(value: float) -> int:
    return 0 if value < 0.5 else 1 if value < 0.8 else 2


def fit_calibration(rows: list[dict]) -> dict[int, float]:
    bins = {index: [] for index in range(3)}
    for row in rows:
        if row["confidence"] is not None:
            bins[confidence_bin(row["confidence"])].append(row["prediction"] == row["gold"])
    return {
        index: (sum(values) + 1) / (len(values) + 2) for index, values in bins.items() if values
    }


def apply_calibration(rows: list[dict], estimates: dict[int, float]) -> list[dict]:
    return [
        {
            **row,
            "confidence": estimates.get(confidence_bin(row["confidence"]))
            if row["confidence"] is not None
            else None,
        }
        for row in rows
    ]


def acceptance(rows: list[dict], threshold: float) -> dict:
    by_group = defaultdict(list)
    accepted = []
    for row in rows:
        if row["confidence"] is not None and row["confidence"] >= threshold:
            incorrect = row["prediction"] != row["gold"]
            by_group[row["query_group"]].append(incorrect)
            accepted.append(incorrect)
    n = len(by_group)
    upper = None
    if n:
        rate = sum(any(outcomes) for outcomes in by_group.values()) / n
        z = 1.6448536269514722
        upper = (rate + z * z / (2 * n) + z * sqrt(rate * (1 - rate) / n + z * z / (4 * n * n))) / (
            1 + z * z / n
        )
    return {
        "threshold": threshold,
        "accepted": len(accepted),
        "coverage": divide(len(accepted), len(rows)),
        "risk": sum(accepted) / len(accepted) if accepted else None,
        "accepted_query_groups": n,
        "cluster_error_upper_95": upper,
        "eligible": n >= 60 and upper is not None and upper <= 0.05,
    }
