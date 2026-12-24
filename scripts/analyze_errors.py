"""Where the fixed hybrid is right and wrong, on validation (no model is fitted).

    uv run python scripts/analyze_errors.py

Reads the lists that the rehearsal of the final evaluation saved, and only ratings from before
2022-07-01: nothing of the test period. Explains the frozen model, changes no setting.
Writes reports/reference/error_analysis.json, which scripts/plot_errors.py draws. Findings are in
docs/ERROR_ANALYSIS.md.
"""

import json

import numpy as np
import pandas as pd
from final_evaluation import load_window

from recsys.evaluation.errors import (
    film_table,
    mean_with_interval,
    random_ndcg_at_5,
    recall_with_interval,
    split_evenly_within,
    taste_diversity,
)
from recsys.evaluation.final import window_data
from recsys.pipeline import (
    REPO_ROOT,
    film_vectors_by_movie_id,
    load_config,
    release_dates_by_movie_id,
)

USERS_PATH = REPO_ROOT / "data" / "reports" / "final_rehearsal" / "users.parquet"
OUTPUT = REPO_ROOT / "reports" / "reference" / "error_analysis.json"
HYBRID, ALS, BIAS = "Hybrid (fixed)", "MF NumPy (ALS)", "Bias baseline"
POPULARITY = "Popularity (liked count)"
LIKED = 4

HISTORY = {"5-9": (5, 10), "10-19": (10, 20), "20-29": (20, 30), "30-39": (30, 40), "40+": (40, 99)}
RATING_COUNT = {
    "under 3,500": (0, 3500),
    "3,500-7,500": (3500, 7500),
    "7,500-11,000": (7500, 11000),
    "over 11,000": (11000, 10**6),
}
AGE_IN_YEARS = {"under 3": (0, 3), "3 to 6": (3, 6), "6 to 11": (6, 11), "over 11": (11, 99)}
# The five live-action Spider-Man films with Tobey Maguire and Andrew Garfield.
OLD_SPIDER_MAN = [5349, 8636, 52722, 95510, 110553]


def main() -> None:
    window = load_config("final/protocol")["windows"]["rehearsal"]
    ratings, catalog = load_window(window)
    released = release_dates_by_movie_id(catalog)
    data = window_data(ratings, released, window, load_config("data"), "window_start")
    history = data.history
    titles = catalog.dropna(subset=["movie_id"]).set_index("movie_id")["title"]
    lists = {
        scenario: {name: model_lists(table) for name, table in part.groupby("model")}
        for scenario, part in pd.read_parquet(USERS_PATH).groupby("scenario")
    }
    known = lists["T0"]
    seen = history.groupby("user_id")["movie_id"].agg(set).to_dict()
    candidates = set(data.candidate_movie_ids)
    films = film_table(known[HYBRID], seen, candidates)
    films["title"] = titles.reindex(films.index)
    films["ratings"] = history.groupby("movie_id").size()
    films["average"] = history.groupby("movie_id")["rating"].mean()
    films["age"] = (pd.Timestamp(window["start"]) - released.reindex(films.index)).dt.days / 365.25

    result = {
        "note": "Validation results, 2021-07 to 2022-06. Not the test set.",
        "users": user_groups(known, history, candidates, film_vectors_by_movie_id(catalog)),
        "slots": slot_outcomes(known[HYBRID], data.target),
        "films": films.reset_index(names="movie_id").to_dict("records"),
        "groups": {
            "ratings": film_groups(films, known[HYBRID], "ratings", RATING_COUNT),
            "age": film_groups(films, known[HYBRID], "age", AGE_IN_YEARS),
        },
        "popularity_bias": popularity_bias(films, known),
        "old_spider_man": old_spider_man(
            data.target, history, set(known[HYBRID].index), candidates
        ),
        "als": against_als(known, titles),
        "new_films": new_films(lists["T1"][HYBRID], released, titles, window["start"]),
        "examples": examples(known, history, titles),
    }
    OUTPUT.write_text(json.dumps(rounded(result), indent=1, ensure_ascii=False) + "\n")
    print(f"Wrote {OUTPUT.relative_to(REPO_ROOT)}")


def model_lists(table: pd.DataFrame) -> pd.DataFrame:
    table = table.set_index("user_id")[["ndcg@5", "shown", "liked"]]
    table["shown"] = table["shown"].map(lambda films: list(films)[:5])
    return table


def user_groups(
    known: dict, history: pd.DataFrame, candidates: set[int], vectors: pd.DataFrame
) -> dict:
    hybrid = known[HYBRID]
    liked = history[history["rating"] >= LIKED].groupby("user_id")["movie_id"].agg(list)
    users = pd.DataFrame({name: known[name]["ndcg@5"] for name in (HYBRID, ALS, POPULARITY)})
    users["history"] = history.groupby("user_id").size()
    seen = history[history["movie_id"].isin(candidates)].groupby("user_id").size()
    users["Random order"] = [
        random_ndcg_at_5(len(hybrid.at[u, "liked"]), len(candidates) - seen[u]) for u in users.index
    ]
    users["diversity"] = [taste_diversity(liked.get(u, []), vectors) for u in users.index]
    models = (HYBRID, ALS, POPULARITY, "Random order")

    by_history = {}
    for label, (start, end) in HISTORY.items():
        group = users[users["history"].between(start, end - 1)]
        by_history[label] = {name: mean_with_interval(group[name]) for name in models}
        by_history[label]["hybrid_minus_als"] = mean_with_interval(group[HYBRID] - group[ALS])
    with_taste = users.dropna(subset=["diversity"])
    third = split_evenly_within(with_taste["diversity"], with_taste["history"])
    by_diversity = {}
    for number, label in enumerate(("narrow", "middle", "broad")):
        group = with_taste[third == number]
        by_diversity[label] = {name: mean_with_interval(group[name]) for name in models} | {
            "average_diversity": group["diversity"].mean(),
            "average_history": group["history"].mean(),
        }
    return {
        "by_history": by_history,
        "by_diversity": by_diversity,
        "without_a_hit": (hybrid["ndcg@5"] == 0).mean(),
    }


def slot_outcomes(hybrid: pd.DataFrame, target: pd.DataFrame) -> dict:
    """What happened with every film shown: liked, rated lower, or never rated in the window."""
    given = target.set_index(["user_id", "movie_id"])["rating"]
    slots = hybrid["shown"].explode()
    rating = given.reindex(pd.MultiIndex.from_arrays([slots.index, slots.to_numpy()]))
    return {
        "slots": len(slots),
        "liked": (rating >= LIKED).mean(),
        "rated_lower": (rating < LIKED).mean(),
        "not_rated": rating.isna().mean(),
    }


def film_groups(films: pd.DataFrame, hybrid: pd.DataFrame, column: str, groups: dict) -> dict:
    shares = films[["available", "shown", "liked"]] / films[["available", "shown", "liked"]].sum()
    result = {}
    for label, (start, end) in groups.items():
        inside = films[column].between(start, end, inclusive="left")
        result[label] = {
            "films": int(inside.sum()),
            **shares[inside].sum().to_dict(),
            **recall_with_interval(hybrid, set(films.index[inside])),
        }
    return result


def popularity_bias(films: pd.DataFrame, known: dict) -> dict:
    rates = pd.DataFrame(
        {
            "shown": films["shown"] / films["available"],
            "liked": films["liked"] / films["available"],
            "ratings": films["ratings"],
            "average": films["average"],
        }
    )
    top = films["shown"].nlargest(10).index
    hybrid = known[HYBRID]["shown"]
    return {
        "spearman": rates.corr("spearman")
        .loc[["shown", "liked"], ["ratings", "average"]]
        .T.to_dict(),
        "ten_most_shown": {c: films.loc[top, c].sum() / films[c].sum() for c in ("shown", "liked")},
        "films_shared_with": {
            name: np.mean([len(set(a) & set(b)) for a, b in zip(hybrid, other, strict=True)])
            for name in (BIAS, POPULARITY, ALS)
            for other in [known[name]["shown"].reindex(hybrid.index)]
        },
        "different_lists": hybrid.map(tuple).nunique(),
    }


def old_spider_man(
    target: pd.DataFrame, history: pd.DataFrame, users: set[int], candidates: set[int]
) -> dict:
    """Share of all likes that went to the old Spider-Man films, before and in the window."""

    def share(table: pd.DataFrame) -> float:
        likes = table[(table["rating"] >= LIKED) & table["movie_id"].isin(candidates)]
        return likes["movie_id"].isin(OLD_SPIDER_MAN).mean()

    day = pd.to_datetime(target["timestamp"], unit="s")
    past = pd.to_datetime(history["timestamp"], unit="s")
    ours = target["user_id"].isin(users)
    return {
        "2018-07 to 2021-06": share(history[past >= "2018-07-01"]),
        "2021-07 to 2021-11": share(target[ours & (day < "2021-12-01")]),
        "2021-12": share(target[ours & (day >= "2021-12-01") & (day < "2022-01-01")]),
        "2022-01 to 2022-06": share(target[ours & (day >= "2022-01-01")]),
    }


def against_als(known: dict, titles: pd.Series) -> dict:
    hybrid, als = known[HYBRID], known[ALS]
    difference = hybrid["ndcg@5"] - als["ndcg@5"]
    rows = []
    for user_id in hybrid.index:
        ours, theirs = set(hybrid.at[user_id, "shown"]), set(als.at[user_id, "shown"])
        liked = set(hybrid.at[user_id, "liked"])
        rows += [("added", film, film in liked) for film in ours - theirs]
        rows += [("dropped", film, film in liked) for film in theirs - ours]
    swaps = pd.DataFrame(rows, columns=["side", "film", "hit"])
    per_film = swaps.groupby(["side", "film"])["hit"].agg(["size", "sum"])
    better, worse = difference[difference > 1e-9], difference[difference < -1e-9]

    def same_hits(users: pd.Index) -> int:
        """Users for whom both lists hold the same liked films, only in another order."""
        found = [
            {name: set(known[name].at[u, "shown"]) & set(hybrid.at[u, "liked"]) for name in known}
            for u in users
        ]
        return sum(hits[HYBRID] == hits[ALS] for hits in found)

    return {
        "hybrid_better": {
            "users": len(better),
            "average": better.mean(),
            "only_order": same_hits(better.index),
        },
        "als_better": {
            "users": len(worse),
            "average": -worse.mean(),
            "only_order": same_hits(worse.index),
        },
        "equal": len(difference) - len(better) - len(worse),
        "same_five_films": np.mean(
            [set(a) == set(b) for a, b in zip(hybrid["shown"], als["shown"], strict=True)]
        ),
        **{
            side: {
                "slots": int((swaps["side"] == side).sum()),
                "hits": int(swaps.loc[swaps["side"] == side, "hit"].sum()),
                "films": [
                    {"title": titles[film], "slots": int(row["size"]), "hits": int(row["sum"])}
                    for film, row in per_film.loc[side].nlargest(8, "size").iterrows()
                ],
            }
            for side in ("added", "dropped")
        },
    }


def new_films(hybrid: pd.DataFrame, released: pd.Series, titles: pd.Series, start: str) -> dict:
    """T1: films released during the window, which had no ratings when the lists were made."""
    shown, liked = hybrid["shown"].explode(), hybrid["liked"].explode()
    hits = pd.Series(
        [f for a, b in zip(hybrid["shown"], hybrid["liked"], strict=True) for f in set(a) & set(b)]
    ).value_counts()
    new = set(released.index[released >= start]) & (set(shown) | set(liked))
    films = [
        {
            "title": titles[film],
            "released": str(released[film].date()),
            "shown": (shown == film).sum() / len(hybrid),
            "liked": (liked == film).sum() / len(hybrid),
            "recall": hits.get(film, 0) / max(1, (liked == film).sum()),
        }
        for film in new
    ]
    return {
        "users": len(hybrid),
        "share_of_slots": shown.isin(new).mean(),
        "share_of_likes": liked.isin(new).mean(),
        "films": sorted(films, key=lambda film: -film["shown"]),
    }


def examples(known: dict, history: pd.DataFrame, titles: pd.Series) -> dict:
    """Three users, chosen by a rule and not by eye. No user ids are written."""
    table = pd.DataFrame({name: known[name]["ndcg@5"] for name in (HYBRID, ALS, POPULARITY)})
    size = history.groupby("user_id").size().reindex(table.index)
    likes = known[HYBRID]["liked"].map(len)
    usual = table[size.between(10, 30) & likes.between(3, 6)]  # enough to judge, not extreme
    chosen = {
        "best against popularity": (usual[HYBRID] - usual[POPULARITY]).idxmax(),
        "no hit, most likes missed": likes[usual.index[usual[HYBRID] == 0]].idxmax(),
        "best for ALS against hybrid": (usual[ALS] - usual[HYBRID]).idxmax(),
    }

    def shown(name: str, user_id: int) -> list[str]:
        liked = set(known[HYBRID].at[user_id, "liked"])
        return [
            titles[f] + (" (liked)" if f in liked else "") for f in known[name].at[user_id, "shown"]
        ]

    top = history.sort_values(["rating", "timestamp"], ascending=False)
    return {
        "users_to_choose_from": len(usual),
        "chosen": {
            rule: {
                "history": int(size[u]),
                "some_favorites": list(titles[top[top["user_id"] == u]["movie_id"].head(4)]),
                "liked_later": list(titles[list(known[HYBRID].at[u, "liked"])]),
                "ndcg": table.loc[u].to_dict(),
                "hybrid": shown(HYBRID, u),
                "als": shown(ALS, u),
            }
            for rule, u in chosen.items()
        },
    }


def rounded(value):
    """Plain Python numbers with four decimals, so that a rerun gives the same file."""
    if isinstance(value, dict):
        return {str(key): rounded(item) for key, item in value.items()}
    if isinstance(value, list):
        return [rounded(item) for item in value]
    if isinstance(value, float | np.floating):
        return round(float(value), 4)
    return int(value) if isinstance(value, np.integer) else value


if __name__ == "__main__":
    main()
