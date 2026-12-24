"""Draw the personalization analysis from its saved numbers (no model is run).

    uv run python scripts/plot_personalization.py

Reads reports/reference/personalization.json, writes two figures to reports/figures/.
"""

import json

import matplotlib
import matplotlib.pyplot as plt
from plot_gate import COLORS, FIGURES, GRID, INK, MUTED, style

from recsys.pipeline import REPO_ROOT

matplotlib.use("Agg")

RESULTS = REPO_ROOT / "reports" / "reference" / "personalization.json"
PICKS = "3 picks"
MODELS = {"hybrid": "Fixed hybrid", "bias": "Bias baseline", "content": "Content"}
VARIANTS = {  # ranking -> (label, text offset in points, alignment)
    "hybrid": ("Fixed hybrid (served)", (-7, 7), "right"),
    "bias": ("Bias baseline", (0, -15), "center"),
    "uncalibrated": ("Hybrid without calibration", (0, -15), "center"),
    "mf, full history": ("MF with the real full history", (0, 10), "center"),
    "content": ("Content", (-8, -3), "right"),
    "no_film_bias": ("Hybrid without film bias", (-8, 6), "right"),
    "taste": ("MF taste term alone", (-8, -9), "right"),
    "random": ("Random", (0, -15), "center"),
}


def titles(figure, title: str, subtitle: str) -> None:
    figure.text(0.01, 0.975, title, color=INK, fontsize=12, fontweight="bold", va="top")
    figure.text(0.01, 0.925, subtitle, color=MUTED, fontsize=9, va="top")


def draw_exposure(results: dict) -> None:
    """Share of visitors shown each title: the 16 titles any of the models shows most."""
    data = {m: results["compare"][PICKS][m]["exposure"] for m in MODELS}
    most = sorted(data["hybrid"], key=lambda t: -max(d[t] for d in data.values()))[:16]
    most.sort(key=lambda t: data["hybrid"][t])
    names = [results["titles"][t] for t in most]
    figure, axes = plt.subplots(1, 3, figsize=(11, 6), sharey=True)
    for axis, (model, label) in zip(axes, MODELS.items(), strict=True):
        values = [100 * data[model][t] for t in most]
        axis.barh(names, values, color=COLORS["fixed"], height=0.68)
        for row, value in enumerate(values):
            axis.text(value + 2, row, f"{value:.0f}", va="center", fontsize=8, color=MUTED)
        shown = results["compare"][PICKS][model]["titles_shown"]
        axis.set_title(f"{label}: {shown} of 60 films shown", fontsize=10, color=INK, loc="left")
        axis.set_xlim(0, 108)
        style(axis)
        axis.grid(visible=False, axis="y")
        axis.grid(axis="x", color=GRID, linewidth=0.8)
        axis.set_xlabel("% of visitors", color=MUTED, fontsize=9)
    axes[0].tick_params(axis="y", labelsize=9, colors=INK)
    titles(
        figure,
        "The hybrid shows nearly everyone the same few films",
        "Share of 584 simulated visitors with 3 picks who get the film in their top 5. Validation.",
    )
    figure.tight_layout(rect=(0, 0, 1, 0.89))
    figure.savefig(FIGURES / "personalization_exposure.png", dpi=160)


def draw_causes(results: dict) -> None:
    rankings = results["diagnose"][PICKS]["rankings"]
    figure, axis = plt.subplots(figsize=(9, 5.4))
    for name, (label, offset, align) in VARIANTS.items():
        x, y = rankings[name]["personalization"], rankings[name]["ndcg_at_5"]
        served = name == "hybrid"
        axis.scatter(x, y, s=80 if served else 48, color=COLORS["fixed"] if served else "#8a8a8a")
        axis.annotate(
            label, (x, y), offset, textcoords="offset points", ha=align, fontsize=9, color=INK,
            fontweight="bold" if served else "normal",
        )  # fmt: skip
    axis.set(xlim=(0.2, 1.0), ylim=(0.08, 0.6))
    style(axis)
    axis.set_xlabel("Personalization (mean Jaccard distance between visitors)", color=MUTED)
    axis.set_ylabel("NDCG@5", color=MUTED)
    titles(
        figure,
        "What is popular with everyone is also what makes the list accurate",
        "Same 584 visitors with 3 picks, same candidates, one ingredient changed at a time. "
        "Validation.",
    )
    figure.tight_layout(rect=(0, 0, 1, 0.89))
    figure.savefig(FIGURES / "personalization_causes.png", dpi=160)


def main() -> None:
    results = json.loads(RESULTS.read_text())
    draw_exposure(results)
    draw_causes(results)
    print(f"wrote 2 figures to {FIGURES.relative_to(REPO_ROOT)}")


if __name__ == "__main__":
    main()
