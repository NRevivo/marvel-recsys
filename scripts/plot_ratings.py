"""Draw the explicit ratings experiment from its saved numbers (no model is fitted).

    uv run python scripts/plot_ratings.py

Reads reports/reference/explicit_ratings.json, writes three figures to reports/figures/.
"""

import json

import matplotlib
import matplotlib.pyplot as plt

from recsys.pipeline import REPO_ROOT

matplotlib.use("Agg")

FIGURES = REPO_ROOT / "reports" / "figures"
RESULTS = REPO_ROOT / "reports" / "reference" / "explicit_ratings.json"
INK, MUTED, GRID = "#191919", "#666666", "#e6e6e6"
LENGTHS = ["1", "3", "5", "10", "20"]
# arm -> name, color, marker, line
ARMS = {
    "bias": ("Best rated for everyone", "#8a8a8a", "", "--"),
    "favorites": ("Favorites only (served)", "#257de0", "o", "-"),
    "ratings": ("Star ratings", "#d95926", "D", "-"),
    "posneg": ("Positive / negative", "#1baf7a", "s", "-"),
    "shuffled": ("Shuffled ratings (control)", "#4a3aa7", "^", "-"),
}
WINDOWS = {
    "2017-07-01": "2017-18, constants chosen",
    "2018-07-01": "2018-19, check",
    "2019-07-01": "2019-20, confirmation",
    "2020-07-01": "2020-21, confirmation",
    "2021-07-01": "2021-22, validation",
}


def style(axis) -> None:
    axis.spines[["top", "right"]].set_visible(False)
    axis.spines[["left", "bottom"]].set_color(GRID)
    axis.tick_params(colors=MUTED, length=0, labelsize=8)
    axis.grid(axis="y", color=GRID, linewidth=0.8)
    axis.set_axisbelow(True)


def finish(figure, title: str, subtitle: str, name: str) -> None:
    height = figure.get_figheight()
    figure.text(0.01, 1 - 0.12 / height, title, color=INK, fontsize=12, fontweight="bold", va="top")
    figure.text(0.01, 1 - 0.40 / height, subtitle, color=MUTED, fontsize=9, va="top")
    figure.savefig(FIGURES / name, dpi=160, facecolor="white")
    plt.close(figure)


def draw_lengths(results: dict) -> None:
    """Every measure against the number of ratings, on the confirmation years."""
    panels = {
        "NDCG@5": lambda t: t["ndcg_at_5"],
        "Recall@5": lambda t: t["recall_at_5"],
        "Difference between visitors": lambda t: t["personalization"],
        "Films shown to anyone (share)": lambda t: t["coverage"],
        "Diversity inside a list": lambda t: t["diversity"],
        "Disliked, of the known titles": lambda t: t["disliked_share"],
        "In common with the best rated list": lambda t: t["shared_with_bias"],
        "Visitors with the same first title": lambda t: t["top_1"]["share"],
    }
    arms = results["confirmation"]["arms"]
    figure, axes = plt.subplots(2, 4, figsize=(13, 6.4))
    for axis, (title, value) in zip(axes.flat, panels.items(), strict=True):
        for arm, (label, color, marker, line) in ARMS.items():
            axis.plot(
                range(5), [value(arms[arm][h]) for h in LENGTHS], color=color, marker=marker,
                linestyle=line, linewidth=2, markersize=6, markeredgecolor="white", label=label,
            )  # fmt: skip
        axis.set_xticks(range(5), LENGTHS)
        axis.set_title(title, loc="left", fontsize=9, color=INK)
        style(axis)
    for axis in axes[1]:
        axis.set_xlabel("Titles the visitor rated", fontsize=8, color=MUTED)
    handles, labels = axes[0, 0].get_legend_handles_labels()
    figure.legend(
        handles, labels, loc="lower center", ncols=5, frameon=False, fontsize=9, labelcolor=INK
    )
    figure.tight_layout(rect=(0, 0.05, 1, 0.89), w_pad=2, h_pad=2)
    finish(
        figure, "Star ratings make lists more personal; accuracy follows only with many of them",
        "Confirmation, 2019-07 to 2021-06, the same visitors at every length. Ratings plus "
        "favorites is not drawn: it lies on the star ratings line.",
        "ratings_by_length.png",
    )  # fmt: skip


def draw_windows(results: dict) -> None:
    """NDCG@5 of star ratings minus favorites only, in every year."""
    figure, axes = plt.subplots(1, 5, figsize=(13, 3.8), sharey=True)
    for axis, (start, title) in zip(axes, WINDOWS.items(), strict=True):
        rows = [results["by_window"][start]["ratings"][h] for h in LENGTHS]
        gap = [row["difference"] for row in rows]
        low = [row["difference"] - row["interval"][0] for row in rows]
        high = [row["interval"][1] - row["difference"] for row in rows]
        axis.axhline(0, color=MUTED, linewidth=1)
        axis.errorbar(
            range(5), gap, yerr=[low, high], fmt="D", color=ARMS["ratings"][1], markersize=6,
            elinewidth=2, markeredgecolor="white",
        )  # fmt: skip
        axis.set_xticks(range(5), LENGTHS)
        axis.set_xlim(-0.5, 4.5)
        visitors = results["by_window"][start]["visitors"]
        axis.set_title(f"{title}\n{visitors} visitors", loc="left", fontsize=9, color=INK)
        axis.set_xlabel("Titles rated", fontsize=8, color=MUTED)
        style(axis)
    axes[0].set_ylabel("NDCG@5 against favorites only", fontsize=8, color=MUTED)
    figure.tight_layout(rect=(0, 0, 1, 0.84), w_pad=1.5)
    finish(
        figure, "With 20 ratings the gain appears every year; with 3 or 5 it does not",
        "Star ratings minus favorites only, 95% intervals. Above 0: ratings are more accurate.",
        "ratings_by_year.png",
    )  # fmt: skip


def draw_trade_off(results: dict) -> None:
    """Accuracy against personalization, mean over 3, 5 and 10 ratings."""
    names = {**{arm: ARMS[arm][0] for arm in ARMS}, "combined": "Ratings + favorites"}
    places = {  # points from the mark, side of the text
        "combined": (8, 6, "left"), "ratings": (8, -12, "left"), "favorites": (0, 9, "center"),
        "bias": (0, -16, "center"), "posneg": (0, -16, "center"), "shuffled": (0, -16, "center"),
    }  # fmt: skip
    figure, axes = plt.subplots(1, 2, figsize=(11, 4.4))
    stages = {"confirmation": "Confirmation, 2019-21", "validation": "Validation, 2021-22"}
    for axis, (stage, title) in zip(axes, stages.items(), strict=True):
        for arm, name in names.items():
            tables = [results[stage]["arms"][arm][h] for h in ("3", "5", "10")]
            x = sum(t["personalization"] for t in tables) / 3
            y = sum(t["ndcg_at_5"] for t in tables) / 3
            color = "#b8860b" if arm == "combined" else ARMS[arm][1]
            axis.plot(x, y, marker=ARMS.get(arm, ("", "", "P"))[2] or "o", color=color,
                      markersize=9, markeredgecolor="white")  # fmt: skip
            right, up, side = places[arm]
            axis.annotate(name, (x, y), xytext=(right, up), textcoords="offset points",
                          ha=side, fontsize=8, color=INK)  # fmt: skip
        axis.set_title(title, loc="left", fontsize=9, color=INK)
        axis.set_xlabel("Difference between visitors (0 = same list)", fontsize=8, color=MUTED)
        axis.set_xlim(0.1, 0.95)
        axis.margins(y=0.15)
        style(axis)
    axes[0].set_ylabel("NDCG@5", fontsize=8, color=MUTED)
    figure.tight_layout(rect=(0, 0, 1, 0.86), w_pad=2)
    finish(
        figure, "Variety alone is cheap: random stars give the most varied lists, and worse ones",
        "Mean over 3, 5 and 10 ratings. The two panels have different vertical scales.",
        "ratings_trade_off.png",
    )  # fmt: skip


if __name__ == "__main__":
    saved = json.loads(RESULTS.read_text())
    draw_lengths(saved)
    draw_windows(saved)
    draw_trade_off(saved)
