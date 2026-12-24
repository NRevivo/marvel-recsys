"""Validation next to test, from the saved results of the final evaluation (nothing is scored).

    uv run python scripts/summarize_final.py

Reads reports/reference/final_{rehearsal,test}.json and the saved lists of every user. Writes
reports/reference/final_comparison.json (exploratory: not part of the protocol), two figures, and
prints the tables of docs/FINAL_RESULTS.md.
"""

import json

import matplotlib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from recsys.pipeline import REPO_ROOT, SCENARIOS, load_config, release_dates_by_movie_id

matplotlib.use("Agg")

REFERENCE = REPO_ROOT / "reports" / "reference"
FIGURES = REPO_ROOT / "reports" / "figures"
RUNS = {"rehearsal": "Validation", "test": "Test"}
INK, MUTED, GRID = "#191919", "#666666", "#e6e6e6"
COLORS = {"rehearsal": "#b4b4b4", "test": "#257de0"}
COMPARISONS = {
    "beats_popularity": "Popularity, T0",
    "beats_bias": "Bias baseline, T0",
    "keeps_mf_quality": "MF (ALS), T0",
    "beats_content_with_new_films": "Content-based, T1",
}
HYBRID = "Hybrid (fixed)"


def main() -> None:
    results = {run: json.loads((REFERENCE / f"final_{run}.json").read_text()) for run in RUNS}
    scores = pd.DataFrame(
        {
            (scenario, run): {
                name: model[scenario]["ndcg@5"] for name, model in results[run]["models"].items()
            }
            for scenario in SCENARIOS
            for run in RUNS
        }
    )
    comparison = {
        "note": "Exploratory, made after the test. Not part of the protocol.",
        "order_of_models": {
            scenario: round(scores[scenario].corr("spearman").iloc[0, 1], 4)
            for scenario in SCENARIOS
        },
        "new_films": {run: new_films(run) for run in RUNS},
        "no_way_home_t0": no_way_home(),
    }
    text = json.dumps(comparison, indent=1, ensure_ascii=False) + "\n"
    (REFERENCE / "final_comparison.json").write_text(text)
    print(scores.to_string())
    for name, label in COMPARISONS.items():
        for run in RUNS:
            c = results[run]["comparisons"][name]
            baseline = results[run]["models"][c["baseline"]][c["scenario"]]["ndcg@5"]
            print(
                f"{label:20} {run:10} {c['difference']:+.4f} [{c['low']:.4f}, {c['high']:.4f}] "
                f"{100 * c['difference'] / baseline:+.1f}% p={c['p_adjusted']:.4f} {c['passed']}"
            )
    print(text)
    draw_models(scores)
    draw_comparisons(results)


def saved_lists(run: str, scenario: str, model: str) -> pd.DataFrame:
    path = REPO_ROOT / "data" / "reports" / f"final_{run}" / "users.parquet"
    users = pd.read_parquet(path)
    users = users[(users["scenario"] == scenario) & (users["model"] == model)]
    return users.assign(shown=users["shown"].map(lambda films: list(films)[:5]))


def new_films(run: str) -> dict:
    """T1: places and likes of the films released during the window."""
    catalog = pd.read_parquet(REPO_ROOT / load_config("data")["processed_dir"] / "catalog.parquet")
    titles = catalog.dropna(subset=["movie_id"]).set_index("movie_id")["title"]
    released = release_dates_by_movie_id(catalog)
    start = load_config("final/protocol")["windows"][run]["start"]
    users = saved_lists(run, "T1", HYBRID)
    shown, liked = users["shown"].explode(), users["liked"].explode()
    new = set(released.index[released >= start]) & (set(shown) | set(liked))
    return {
        "share_of_places": round(shown.isin(new).mean(), 4),
        "share_of_likes": round(liked.isin(new).mean(), 4),
        "films": {
            titles[film]: {
                "recommended_to": round((shown == film).sum() / len(users), 4),
                "liked_by": round((liked == film).sum() / len(users), 4),
            }
            for film in sorted(new, key=lambda film: -(shown == film).sum())
        },
    }


def no_way_home() -> dict:
    """The most liked film of the T0 test: who recommended it?"""
    film = 263007
    liked = saved_lists("test", "T0", HYBRID)["liked"].map(lambda films: film in films)
    return {"liked_by": round(liked.mean(), 4)} | {
        model: round(saved_lists("test", "T0", model)["shown"].map(lambda f: film in f).mean(), 4)
        for model in (HYBRID, "Bias baseline", "Popularity (liked count)")
    }


def style(axis) -> None:
    axis.spines[["top", "right"]].set_visible(False)
    axis.spines[["left", "bottom"]].set_color(GRID)
    axis.tick_params(colors=MUTED, length=0, labelsize=9)
    axis.tick_params(axis="y", labelcolor=INK)
    axis.grid(axis="x", color=GRID, linewidth=0.8)
    axis.set_axisbelow(True)


def finish(figure, title: str, subtitle: str, name: str) -> None:
    height = figure.get_figheight()
    figure.text(0.01, 1 - 0.12 / height, title, color=INK, fontsize=13, fontweight="bold", va="top")
    figure.text(0.01, 1 - 0.44 / height, subtitle, color=MUTED, fontsize=9.5, va="top")
    figure.savefig(FIGURES / name, dpi=200, facecolor="white")
    plt.close(figure)


def draw_models(scores: pd.DataFrame) -> None:
    order = scores.sort_values(("T0", "test")).index
    y = np.arange(len(order))
    figure, axes = plt.subplots(1, 2, figsize=(10, 5.4), sharey=True)
    panels = {"T0": "T0: films already released", "T1": "T1: new releases included"}
    for axis, (scenario, title) in zip(axes, panels.items(), strict=True):
        table = scores[scenario].loc[order]
        axis.hlines(y, table["rehearsal"], table["test"], color=GRID, linewidth=3, zorder=1)
        for run, label in RUNS.items():
            axis.scatter(
                table[run], y, s=65, color=COLORS[run], edgecolor="white", zorder=2, label=label
            )
        axis.set_xlim(0.1, 0.62)
        axis.set_title(title, loc="left", fontsize=10, color=INK)
        axis.set_xlabel("NDCG@5", fontsize=9, color=MUTED)
        style(axis)
    axes[0].set_yticks(y, order)
    axes[0].get_yticklabels()[list(order).index(HYBRID)].set_fontweight("bold")
    axes[0].legend(frameon=False, fontsize=9, labelcolor=INK, loc="lower right")
    figure.tight_layout(rect=(0, 0, 1, 0.88), w_pad=2)
    finish(
        figure, "The fixed hybrid has the highest NDCG@5 on the test, in both situations",
        "Validation: July 2021 to June 2022. Test: July 2022 to October 2023, scored once. "
        "Other films, partly other users.",
        "final_models.png",
    )  # fmt: skip


def draw_comparisons(results: dict) -> None:
    figure, axis = plt.subplots(figsize=(10, 3.9))
    for row, name in enumerate(reversed(COMPARISONS)):
        for run, shift in (("rehearsal", 0.15), ("test", -0.15)):
            c = results[run]["comparisons"][name]
            axis.plot(
                [c["low"], c["high"]], [row + shift] * 2, color=COLORS[run], linewidth=2.5, zorder=1
            )
            axis.scatter(
                c["difference"], row + shift, s=65, color=COLORS[run], edgecolor="white", zorder=2,
                label=RUNS[run] if row == 0 else None,
            )  # fmt: skip
            axis.annotate(
                f"{c['difference']:+.4f}", (c["high"], row + shift), xytext=(7, 0),
                textcoords="offset points", va="center", fontsize=8, color=MUTED,
            )  # fmt: skip
    axis.axvline(0, color=MUTED, linewidth=0.9)
    axis.plot([-0.01, -0.01], [0.65, 1.35], color=MUTED, linewidth=1.2, linestyle=":")
    axis.annotate(
        "margin 0.01", (-0.01, 1.35), xytext=(-3, 2), textcoords="offset points", ha="right",
        fontsize=8, color=MUTED,
    )  # fmt: skip
    axis.set_yticks(range(len(COMPARISONS)), [f"vs {n}" for n in reversed(COMPARISONS.values())])
    axis.set_xlim(-0.07, 0.33)
    axis.set_xlabel("Hybrid minus baseline, NDCG@5", fontsize=9, color=MUTED)
    style(axis)
    axis.legend(frameon=False, fontsize=9, labelcolor=INK, loc="lower right")
    figure.tight_layout(rect=(0, 0, 1, 0.83))
    finish(
        figure, "All four comparisons fixed in advance pass on the test",
        "Lines are 95% bootstrap intervals over users. For MF the hypothesis is non-inferiority "
        "with a margin of 0.01.",
        "final_comparisons.png",
    )  # fmt: skip


if __name__ == "__main__":
    main()
