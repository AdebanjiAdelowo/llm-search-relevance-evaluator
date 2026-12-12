"""Render self-contained SVGs from aggregate benchmark results."""

from html import escape
from pathlib import Path

COLORS = ("#1d4ed8", "#be185d", "#047857", "#92400e")


def write_figures(report: dict, output: Path, display_names: dict[str, str] | None = None) -> None:
    display_names = display_names or {}
    experiments = report["experiments"]
    judges = [
        (name, experiments[name]) for name in ("D", "E", "F", "G", "H") if name in experiments
    ][:4]
    for metric, x_label, y_label, x_key, y_key in (
        ("calibration", "Mean confidence", "Observed accuracy", "confidence", "accuracy"),
        ("coverage_risk", "Coverage", "Risk", "coverage", "risk"),
    ):
        if not any(summary[metric] for _, summary in judges):
            continue
        elements = [
            '<path d="M55 25 V245 H435" fill="none" stroke="#334155"/>',
            f'<text x="245" y="286" text-anchor="middle">{x_label}</text>',
            f'<text x="14" y="135" transform="rotate(-90 14 135)" '
            f'text-anchor="middle">{y_label}</text>',
        ]
        for tick in range(6):
            elements.extend(
                [
                    f'<text x="{55 + tick * 76}" y="265" text-anchor="middle">'
                    f"{tick / 5:.1f}</text>",
                    f'<text x="44" y="{249 - tick * 44}" text-anchor="end">{tick / 5:.1f}</text>',
                ]
            )
        if metric == "calibration":
            elements.append('<path d="M55 245 L435 25" stroke="#94a3b8" stroke-dasharray="4 4"/>')
        for (name, summary), color in zip(judges, COLORS):
            coords = sorted(
                (point[x_key], point[y_key])
                for point in summary[metric]
                if point[y_key] is not None
            )
            points = [f"{55 + x * 380:.1f},{245 - y * 220:.1f}" for x, y in coords]
            elements.append(f'<polyline points="{" ".join(points)}" fill="none" stroke="{color}"/>')
            for point in points:
                x, y = point.split(",")
                elements.append(f'<circle cx="{x}" cy="{y}" r="3" fill="{color}"/>')
            index = COLORS.index(color)
            elements.append(
                f'<text x="450" y="{40 + 25 * index}" fill="{color}">'
                f"{escape(display_names.get(name, name))}</text>"
            )
        save(output / f"{metric}.svg", elements, metric.replace("_", " "), 540, 300)

    name = next(
        (name for name in ("F", "H", "D", "A") if name in experiments),
        next(iter(experiments), None),
    )
    if name is None:
        return
    matrix = experiments[name]["confusion_matrix"]
    columns = ["E", "S", "C", "I", "Unclassified"]
    elements = [
        '<text x="250" y="26" text-anchor="middle">Predicted class</text>',
        '<text x="16" y="150" transform="rotate(-90 16 150)" '
        'text-anchor="middle">Human label</text>',
    ]
    highest = max(max(row.values()) for row in matrix.values()) or 1
    for index, label in enumerate(columns):
        elements.append(f'<text x="{95 + index * 82}" y="54" text-anchor="middle">{label}</text>')
    for row_index, (gold, row) in enumerate(matrix.items()):
        y = 62 + row_index * 45
        elements.append(f'<text x="44" y="{y + 27}" text-anchor="middle">{gold}</text>')
        for column, count in enumerate(row.values()):
            x = 56 + column * 82
            elements.append(
                f'<rect x="{x}" y="{y}" width="78" height="41" fill="#60a5fa" '
                f'fill-opacity="{0.12 + 0.65 * count / highest:.3f}"/>'
            )
            elements.append(f'<text x="{x + 39}" y="{y + 26}" text-anchor="middle">{count}</text>')
    save(output / "confusion.svg", elements, f"Experiment {name} confusion matrix", 480, 250)


def save(path: Path, elements: list[str], title: str, width: int, height: int) -> None:
    path.write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" font-family="sans-serif" font-size="12">'
        f'<title>{escape(title)}</title><rect width="100%" height="100%" fill="white"/>'
        + "".join(elements)
        + "</svg>\n",
        encoding="utf-8",
    )
