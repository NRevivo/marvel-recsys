"""Draw the gated hybrid experiment from its saved numbers (no model is fitted).

    uv run python scripts/plot_gate.py

Reads reports/reference/gated_hybrid.json, writes three figures to reports/figures/.
"""

import json

import matplotlib
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import LinearSegmentedColormap

from recsys.models.gated_hybrid import Gate
from recsys.pipeline import REPO_ROOT

matplotlib.use("Agg")

FIGURES = REPO_ROOT / "reports" / "figures"
RESULTS = REPO_ROOT / "reports" / "reference" / "gated_hybrid.json"
INK, MUTED, GRID = "#191919", "#666666", "#e6e6e6"
COLORS = {"fixed": "#257de0", "gate": "#d95926", "two_tower": "#1baf7a"}
MARKERS = {"fixed": "o", "gate": "D", "two_tower": "s"}
STAGES = {
    "selection": "A, selection (2017-07 to 2018-06)",
    "confirmation": "B, confirmation (2018-07 to 2019-06)",
    "regression": "C, regression (2019-07 to 2021-06)",
    "final": "Validation (2021-07 to 2022-06)",
}
PANELS = {
    "by_user_history": ("ndcg", "NDCG@5", "Ratings of the user", "requests"),
    "by_film_ratings": ("recall", "Recall@5", "Ratings of the liked film", "liked"),
}


def style(axis) -> None:
    axis.spines[["top", "right"]].set_visible(False)
    axis.spines[["left", "bottom"]].set_color(GRID)
    axis.tick_params(colors=MUTED, length=0, labelsize=8)
    axis.grid(axis="y", color=GRID, linewidth=0.8)
    axis.set_axisbelow(True)


def heading(figure, title: str, subtitle: str) -> None:
    figure.suptitle(
        title, x=0.01, ha="left", color=INK, fontsize=12, fontweight="bold"
    ).set_in_layout(False)
    figure.text(0.01, 0.925, subtitle, color=MUTED, fontsize=9, va="top")


def draw_gates(results: dict) -> None:
    """g over both counts, for the best gate of every form."""
    blues = LinearSegmentedColormap.from_list("blues", ["#ffffff", "#9ec5f4", "#257de0", "#0d366b"])
    users, films = np.geomspace(1, 72, 120), np.geomspace(1, 20_000, 120)
    forms = [form for form in results["best_gates"] if form != "fixed"]
    figure, axes = plt.subplots(1, len(forms), figsize=(12, 4), sharey=True)
    for axis, form in zip(axes, forms, strict=True):
        gate = Gate(**results["best_gates"][form])
        g = gate(users[None, :], films[:, None])
        image = axis.pcolormesh(users, films, g, cmap=blues, vmin=0, vmax=1, rasterized=True)
        axis.set(xscale="log", yscale="log", xlabel="Ratings of the user, $n_u$")
        axis.set_xticks([1, 5, 20, 70], ["1", "5", "20", "70"])
        axis.set_yticks([1, 10, 100, 1000, 10_000], ["1", "10", "100", "1,000", "10,000"])
        axis.minorticks_off()
        axis.axvline(5, color=MUTED, linewidth=1, linestyle=":")
        chosen = " (chosen)" if form == results["chosen_form"] else ""
        axis.set_title(
            f"{form.capitalize()}{chosen}\n$g_{{max}}$ {gate.g_max:g}, $c_u$ {gate.c_u:g}, "
            f"$c_i$ {gate.c_i:g}",
            fontsize=9, color=INK, loc="left",
        )  # fmt: skip
        for n_u, n_i in ((7, 30), (7, 5000), (40, 30), (40, 5000)):
            value = float(gate(np.array(n_u), np.array(n_i)))
            axis.text(
                n_u, n_i, f"{value:.2f}", ha="center", va="center", fontsize=8,
                color="white" if value > 0.45 else INK,
            )  # fmt: skip
        axis.tick_params(colors=MUTED, length=0, labelsize=8)
        axis.xaxis.label.set(color=MUTED, size=9)
    axes[0].set_ylabel("Ratings of the film, $n_i$", color=MUTED, fontsize=9)
    heading(
        figure,
        "The gate: weight g of the Two-Tower, best gate of every form",
        "A film or a user with no ratings has g = 0 (off these log axes). Left of the dotted line "
        "(5 ratings) the windows have no users.",
    )
    figure.tight_layout(rect=(0, 0, 0.93, 0.9))
    bar = figure.colorbar(image, cax=figure.add_axes((0.945, 0.17, 0.012, 0.6)))
    bar.set_label("g", color=MUTED)
    bar.outline.set_visible(False)
    bar.ax.tick_params(colors=MUTED, length=0, labelsize=8)
    figure.savefig(FIGURES / "gated_hybrid_gate.png", dpi=160)
    plt.close(figure)


def shown_form(results: dict) -> str:
    """The chosen gate, or the fullest one if the choice was no gate at all."""
    return results["chosen_form"] if results["chosen_form"] != "fixed" else "both"


def draw_buckets(results: dict, difference: bool) -> None:
    stages = [stage for stage in STAGES if stage in results]
    form = shown_form(results)
    series = {"fixed": "Fixed hybrid", form: f"Gated hybrid ({form})", "two_tower": "Two-Tower"}
    if difference:
        del series["fixed"]
    figure, axes = plt.subplots(
        len(stages), 2, figsize=(11, 3.3 * len(stages) + 0.8), squeeze=False, sharey="col"
    )
    for row, stage in zip(axes, stages, strict=True):
        for axis, (key, (metric, label, x_label, size)) in zip(row, PANELS.items(), strict=True):
            buckets = {k: b for k, b in results[stage][key].items() if b[size] >= 20}
            for i, (name, text) in enumerate(series.items()):
                role = "gate" if name == form else name
                x = np.arange(len(buckets)) + 0.2 * (i - (len(series) - 1) / 2)
                values = [b[name]["difference" if difference else metric] for b in buckets.values()]
                if difference:
                    low, high = np.array([b[name]["interval"] for b in buckets.values()]).T
                    axis.vlines(x, low, high, color=COLORS[role], linewidth=2)
                axis.plot(
                    x, values, MARKERS[role], color=COLORS[role], markersize=5 if difference else 8,
                    markeredgecolor="none" if difference else "white", label=text,
                )  # fmt: skip
            style(axis)
            if difference:
                axis.axhline(0, color=INK, linewidth=1)
            axis.set_xticks(
                range(len(buckets)), [f"{k}\n(n={b[size]:,})" for k, b in buckets.items()]
            )
            axis.set_title(STAGES[stage], fontsize=9, color=INK, loc="left")
            axis.set_ylabel(label + (" minus fixed hybrid" if difference else ""), color=MUTED)
            axis.set_xlabel(x_label, color=MUTED)
            axis.yaxis.label.set_size(9)
            axis.xaxis.label.set_size(9)
    title = "Performance by user history and film popularity"
    note = "n = requests (left) or liked films (right). Buckets with fewer than 20 are left out."
    if difference:
        title = "Difference from the fixed hybrid"
        note = "Bars: 95% bootstrap intervals, clustered by user. " + note
    figure.suptitle(
        title, x=0.01, ha="left", color=INK, fontsize=12, fontweight="bold"
    ).set_in_layout(False)
    top = 1 - 0.36 / figure.get_figheight()
    figure.text(0.01, top, note, color=MUTED, fontsize=9, va="top")
    handles, labels = axes[0, 0].get_legend_handles_labels()
    figure.legend(
        handles, labels, loc="upper right", ncols=3, frameon=False, fontsize=9, labelcolor=INK
    )
    figure.tight_layout(rect=(0, 0, 1, 1 - 0.6 / figure.get_figheight()))
    name = "difference" if difference else "performance"
    figure.savefig(FIGURES / f"gated_hybrid_{name}.png", dpi=160)
    plt.close(figure)


def main() -> None:
    results = json.loads(RESULTS.read_text())
    draw_gates(results)
    draw_buckets(results, difference=False)
    draw_buckets(results, difference=True)
    print(f"Figures: {FIGURES.relative_to(REPO_ROOT)}/gated_hybrid_*.png")


if __name__ == "__main__":
    main()
