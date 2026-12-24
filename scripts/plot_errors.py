"""Draw the error analysis from its saved numbers.

    uv run python scripts/plot_errors.py

Reads reports/reference/error_analysis.json, writes five figures to reports/figures/.
"""

import json

import matplotlib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from recsys.pipeline import REPO_ROOT

matplotlib.use("Agg")

FIGURES = REPO_ROOT / "reports" / "figures"
RESULTS = REPO_ROOT / "reports" / "reference" / "error_analysis.json"
INK, MUTED, GRID = "#191919", "#666666", "#e6e6e6"
SHOWN, LIKED, NEUTRAL = "#257de0", "#d95926", "#b4b4b4"  # the same meaning in every figure
POPULARITY = "#4a3aa7"
SCOPE = "Validation, July 2021 to June 2022."
YEARS = {26764: 1990, 5349: 2002, 3793: 2000}  # titles that need a year


def style(axis, grid: str = "y") -> None:
    axis.spines[["top", "right"]].set_visible(False)
    axis.spines[["left", "bottom"]].set_color(GRID)
    axis.tick_params(colors=MUTED, length=0, labelsize=9)
    axis.grid(axis=grid, color=GRID, linewidth=0.8)
    axis.set_axisbelow(True)


def finish(figure, title: str, subtitle: str, name: str) -> None:
    height = figure.get_figheight()
    figure.text(0.01, 1 - 0.12 / height, title, color=INK, fontsize=13, fontweight="bold", va="top")
    figure.text(0.01, 1 - 0.44 / height, subtitle, color=MUTED, fontsize=9.5, va="top")
    figure.savefig(FIGURES / name, dpi=200, facecolor="white")
    plt.close(figure)


def draw_users(users: dict) -> None:
    lines = {
        "Hybrid (fixed)": ("Hybrid", SHOWN, "o", "-"),
        "Popularity (liked count)": ("Popularity", POPULARITY, "s", "-"),
        "Random order": ("Random order", NEUTRAL, "", "--"),
    }
    figure, axes = plt.subplots(1, 2, figsize=(10, 4.4), sharey=True, width_ratios=(5, 3))
    panels = (
        (axes[0], users["by_history"], "By number of ratings in the history"),
        (axes[1], users["by_diversity"], "By taste diversity, at equal history"),
    )
    for axis, groups, title in panels:
        x = np.arange(len(groups))
        for model, (label, color, marker, line) in lines.items():
            values = pd.DataFrame([group[model] for group in groups.values()])
            axis.plot(
                x, values["mean"], color=color, marker=marker, linestyle=line, linewidth=2,
                markersize=7, markeredgecolor="white", label=label,
            )  # fmt: skip
            if model != "Random order":
                axis.fill_between(x, values["low"], values["high"], color=color, alpha=0.13, lw=0)
        counts = [group["Hybrid (fixed)"]["users"] for group in groups.values()]
        axis.set_xticks(x, [f"{name}\n{n} users" for name, n in zip(groups, counts, strict=True)])
        axis.set_xlim(-0.3, len(groups) - 0.7)
        axis.set_title(title, loc="left", fontsize=10, color=INK)
        style(axis)
    axes[0].set_ylim(0, 0.9)
    axes[0].set_ylabel("NDCG@5", fontsize=9, color=MUTED)
    axes[0].legend(frameon=False, fontsize=9, labelcolor=INK, loc="upper left")
    figure.tight_layout(rect=(0, 0, 1, 0.86), w_pad=2)
    finish(
        figure, "Longer histories score higher; diverse taste makes no visible difference",
        f"{SCOPE} Bands are 95% intervals over users. Random order also rises, because fewer "
        "unseen films are left.",
        "errors_users.png",
    )  # fmt: skip


def draw_films(films: pd.DataFrame) -> None:
    """Share of the slots minus share of the likes, the largest differences on both sides."""
    gap = 100 * (films["shown"] / films["shown"].sum() - films["liked"] / films["liked"].sum())
    gap = gap.sort_values()
    chosen = pd.concat([gap.head(9), gap.tail(9)])
    names = [
        f"{films.at[f, 'title']} ({YEARS[f]})" if f in YEARS else films.at[f, "title"]
        for f in chosen.index
    ]
    figure, axis = plt.subplots(figsize=(10, 6))
    colors = [SHOWN if value > 0 else LIKED for value in chosen]
    axis.barh(range(len(chosen)), chosen, color=colors, height=0.66)
    for y, (film, value) in enumerate(chosen.items()):
        text = f"{films.at[film, 'hits']} of {films.at[film, 'shown']} shown were liked"
        if value < 0:
            text = f"{films.at[film, 'hits']} of {films.at[film, 'liked']} likes found"
        axis.annotate(
            text, (value, y), xytext=(5 if value > 0 else -5, 0), textcoords="offset points",
            ha="left" if value > 0 else "right", va="center", fontsize=8, color=MUTED,
        )  # fmt: skip
    axis.axvline(0, color=MUTED, linewidth=0.8)
    axis.set_yticks(range(len(chosen)), names)
    axis.set_xlim(chosen.min() - 2, chosen.max() + 2.4)
    axis.set_xlabel(
        "Share of recommendations minus share of likes (percentage points)", fontsize=9, color=MUTED
    )
    style(axis, "x")
    axis.tick_params(axis="y", labelcolor=INK)
    figure.tight_layout(rect=(0, 0, 1, 0.9))
    finish(
        figure, "Over-recommended: acclaimed films. Missed: the older Spider-Man films",
        f"{SCOPE} The fixed hybrid's five films for each of 771 users, against what they went on "
        "to rate 4 stars or more.",
        "errors_films.png",
    )  # fmt: skip


def draw_groups(groups: dict) -> None:
    bars = {
        "available": ("Unseen films available", NEUTRAL),
        "liked": ("Likes", LIKED),
        "shown": ("Recommendations", SHOWN),
    }
    figure, axes = plt.subplots(1, 2, figsize=(10, 4.6), sharey=True)
    titles = {"ratings": "By number of ratings", "age": "By years since release"}
    for axis, (name, title) in zip(axes, titles.items(), strict=True):
        table = pd.DataFrame(groups[name]).T
        for i, (column, (label, color)) in enumerate(bars.items()):
            x = np.arange(len(table)) + (i - 1) * 0.27
            axis.bar(x, 100 * table[column], width=0.24, color=color, label=label)
        labels = [f"{group}\nrecall {row['recall']:.2f}" for group, row in table.iterrows()]
        axis.set_xticks(range(len(table)), labels)
        axis.set_title(title, loc="left", fontsize=10, color=INK)
        style(axis)
    axes[0].set_ylabel("Share (%)", fontsize=9, color=MUTED)
    axes[0].set_ylim(0, 56)
    axes[0].legend(frameon=False, fontsize=9, labelcolor=INK, loc="upper left")
    figure.tight_layout(rect=(0, 0, 1, 0.87), w_pad=2)
    finish(
        figure, "Old films and rarely rated films get less room than their likes",
        f"{SCOPE} Recall: share of the likes in the group that was among the five recommendations.",
        "errors_film_groups.png",
    )  # fmt: skip


def draw_popularity_bias(films: pd.DataFrame, bias: dict) -> None:
    shown = 100 * films["shown"] / films["available"]
    figure, axes = plt.subplots(1, 2, figsize=(10, 4.8), sharey=True)
    right, left, above = (7, -3), (-7, -3), (0, 7)
    panels = (
        (axes[0], "ratings", "Number of ratings before July 2021",
         {195159: right, 168252: right, 59315: above, 3793: above}),
        (axes[1], "average", "Average rating before July 2021",
         {195159: left, 168252: left, 59315: left, 115617: left, 3793: above, 26764: (1, 8)}),
    )  # fmt: skip
    for axis, column, label, names in panels:
        axis.scatter(
            films[column], shown, s=46, color=SHOWN, alpha=0.8, edgecolor="white", linewidth=1
        )
        for film, offset in names.items():
            title = films.at[film, "title"] + (f" ({YEARS[film]})" if film in YEARS else "")
            axis.annotate(
                title, (films.at[film, column], shown[film]), xytext=offset, fontsize=8, color=INK,
                textcoords="offset points",
                ha="center" if offset[0] == 0 else "left" if offset[0] > 0 else "right",
            )  # fmt: skip
        axis.set_xlabel(label, fontsize=9, color=MUTED)
        correlation = bias["spearman"]["shown"][column]
        axis.set_title(f"Rank correlation {correlation:.2f}", loc="left", fontsize=10, color=INK)
        style(axis)
    axes[0].xaxis.set_major_formatter(lambda value, _: f"{value:,.0f}")
    axes[0].set_ylabel("Recommended to (% of users who had not rated it)", fontsize=9, color=MUTED)
    figure.tight_layout(rect=(0, 0, 1, 0.87), w_pad=2)
    finish(
        figure, "Recommendations track the average rating more than the number of ratings",
        f"{SCOPE} One dot per film, 60 films.",
        "errors_popularity_bias.png",
    )  # fmt: skip


def draw_new_films(new: dict) -> None:
    films = new["films"][::-1]
    y = np.arange(len(films))
    shown, liked = (np.array([100 * film[key] for film in films]) for key in ("shown", "liked"))
    figure, axis = plt.subplots(figsize=(10, 4.2))
    axis.hlines(y, liked, shown, color=GRID, linewidth=3, zorder=1)
    for values, color, label in ((liked, LIKED, "Liked by"), (shown, SHOWN, "Recommended to")):
        axis.scatter(values, y, s=75, color=color, edgecolor="white", zorder=2, label=label)
    axis.set_yticks(y, [f"{film['title']}  ({film['released'][:7]})" for film in films])
    axis.set_xlabel("Share of the 1,357 users (%)", fontsize=9, color=MUTED)
    axis.set_xlim(-2, 100)
    style(axis, "x")
    axis.tick_params(axis="y", labelcolor=INK)
    axis.legend(frameon=False, fontsize=9, labelcolor=INK, loc="lower right")
    figure.tight_layout(rect=(0, 0, 1, 0.85))
    finish(
        figure, "Most new films are recommended far more often than they are liked",
        f"{SCOPE} Films released during the window (T1), ranked before anybody had rated them.",
        "errors_new_films.png",
    )  # fmt: skip


if __name__ == "__main__":
    results = json.loads(RESULTS.read_text())
    films = pd.DataFrame(results["films"]).set_index("movie_id")
    draw_users(results["users"])
    draw_films(films)
    draw_groups(results["groups"])
    draw_popularity_bias(films, results["popularity_bias"])
    draw_new_films(results["new_films"])
