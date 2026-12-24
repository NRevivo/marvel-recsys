"""Draw the rating switch experiment from its saved numbers (no model is fitted).

    uv run python scripts/plot_switch.py

Reads reports/reference/rating_switch.json, writes three figures to reports/figures/.
"""

import json

import matplotlib
import matplotlib.pyplot as plt

from recsys.pipeline import REPO_ROOT

matplotlib.use("Agg")

FIGURES = REPO_ROOT / "reports" / "figures"
RESULTS = REPO_ROOT / "reports" / "reference" / "rating_switch.json"
INK, MUTED, GRID = "#191919", "#666666", "#e6e6e6"
LENGTHS = ["1", "3", "5", "10", "15", "20"]
# policy -> name, color, marker
POLICIES = {
    "favorites": ("Favorites only (served)", "#257de0", "o"),
    "ratings": ("Star ratings always", "#d95926", "D"),
    "soft_20": ("Gradual blend", "#1baf7a", "s"),
    "hard_10": ("Switch at 10", "#4a3aa7", "^"),
    "hard_20": ("Switch at 20", "#8a8a8a", "v"),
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


def intervals(axis, rows: list[dict], policy: str, labels: list[str]) -> None:
    """Differences with their 95% intervals, on a zero line."""
    gap = [row["difference"] for row in rows]
    error = [
        [row["difference"] - row["interval"][0] for row in rows],
        [row["interval"][1] - row["difference"] for row in rows],
    ]
    _, color, marker = POLICIES[policy]
    axis.axhline(0, color=MUTED, linewidth=1)
    axis.errorbar(range(len(rows)), gap, yerr=error, fmt=marker, color=color, markersize=6,
                  elinewidth=2, markeredgecolor="white")  # fmt: skip
    axis.set_xticks(range(len(rows)), labels)
    axis.set_xlim(-0.5, len(rows) - 0.5)
    style(axis)


def draw_lengths(results: dict) -> None:
    figure, axes = plt.subplots(1, 2, figsize=(10, 3.9), sharey=True)
    for axis, policy in zip(axes, ("ratings", "soft_20"), strict=True):
        by_length = results["against_favorites_by_length"][policy]
        intervals(axis, [by_length[h]["ndcg"] for h in LENGTHS], policy, LENGTHS)
        axis.set_title(POLICIES[policy][0], loc="left", fontsize=9, color=INK)
        axis.set_xlabel("Usable ratings", fontsize=8, color=MUTED)
    axes[0].set_ylabel("NDCG@5 against favorites only", fontsize=8, color=MUTED)
    figure.tight_layout(rect=(0, 0, 1, 0.84), w_pad=2)
    finish(
        figure, "From 10 ratings on, stars alone are not better than favorites in these years",
        "95% intervals. A switch is 0 before its threshold and equals the left panel after it.",
        "switch_by_length.png",
    )  # fmt: skip


def draw_years(results: dict) -> None:
    figure, axes = plt.subplots(1, 3, figsize=(12, 3.9), sharey=True)
    least = 100  # window_rules.min_visitors
    for axis, policy in zip(axes, ("hard_10", "hard_20", "soft_20"), strict=True):
        years = {start: row for start, row in results["by_window"][policy].items()
                 if row["visitors"] >= least}  # fmt: skip
        labels = [f"{start[:4]}-{int(start[2:4]) + 1}\nn={row['visitors']}"
                  for start, row in years.items()]  # fmt: skip
        intervals(axis, list(years.values()), policy, labels)
        axis.set_title(POLICIES[policy][0], loc="left", fontsize=9, color=INK)
    axes[0].set_ylabel("NDCG@5 against favorites only", fontsize=8, color=MUTED)
    figure.tight_layout(rect=(0, 0, 1, 0.84), w_pad=2)
    finish(
        figure, "Neither switch is better in most years; the blend is never clearly worse",
        "Where each policy differs from favorites (10+ ratings; 20 for the switch at 20). Years "
        "with fewer than 100 visitors are left out.",
        "switch_by_year.png",
    )  # fmt: skip


def draw_stability(results: dict) -> None:
    figure, axis = plt.subplots(figsize=(8.6, 4.2))
    for policy in ("ratings", "soft_20", "favorites"):
        name, color, _ = POLICIES[policy]
        steps = results["stability"][policy]
        axis.plot([int(n) for n in steps], [row["replaced"] for row in steps.values()],
                  color=color, linewidth=2, label=name)  # fmt: skip
    for policy, n in (("hard_10", "10"), ("hard_20", "20")):
        name, color, marker = POLICIES[policy]
        value = results["stability"][policy][n]["replaced"]
        axis.plot(int(n), value, marker=marker, markersize=10, color=color,
                  markeredgecolor="white", linestyle="", label=name)  # fmt: skip
        axis.annotate(f"{value:.2f}", (int(n), value), xytext=(9, -3), fontsize=9, color=INK,
                      textcoords="offset points")  # fmt: skip
    axis.set_ylim(0, 1)
    axis.set_xticks(range(2, 22, 2))
    axis.set_xlabel("The rating that was just added", fontsize=8, color=MUTED)
    axis.set_ylabel("Titles of the top 5 it replaced", fontsize=8, color=MUTED)
    axis.legend(frameon=False, fontsize=9, labelcolor=INK, loc="upper right", ncols=2)
    style(axis)
    figure.tight_layout(rect=(0, 0, 1, 0.86))
    finish(
        figure, "A switch causes one visible jump; the blend spreads it out",
        "Mean over visitors. The newly rated title itself is not counted.",
        "switch_stability.png",
    )  # fmt: skip


if __name__ == "__main__":
    saved = json.loads(RESULTS.read_text())
    draw_lengths(saved)
    draw_years(saved)
    draw_stability(saved)
