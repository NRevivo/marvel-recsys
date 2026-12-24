"""Error analysis from saved top lists: where a model is good, and which films it gets wrong.

Nothing is fitted here. The input is one row per user (what was shown, what they liked later).
"""

import numpy as np
import pandas as pd

from recsys.evaluation.rolling import clustered_bootstrap

DISCOUNTS = 1 / np.log2(np.arange(2, 7))  # positions 1 to 5


def random_ndcg_at_5(liked: int, candidates: int) -> float:
    """Expected NDCG@5 of a random order.

    Every position holds a liked film with probability liked / candidates. Needed because a user
    who has rated almost everything has few films left, and any order looks good.
    """
    dcg = liked / candidates * DISCOUNTS[: min(5, candidates)].sum()
    return float(dcg / DISCOUNTS[: min(5, liked)].sum())


def taste_diversity(films: list[int], vectors: pd.DataFrame) -> float:
    """Average content distance (1 - cosine) between the films a user liked. NaN below two."""
    if len(films) < 2:
        return float("nan")
    x = vectors.loc[films].to_numpy(dtype=float)
    x = x / np.linalg.norm(x, axis=1, keepdims=True)
    n = len(films)
    return float(1 - ((x @ x.T).sum() - n) / (n * (n - 1)))


def split_evenly_within(values: pd.Series, control: pd.Series, parts: int = 3) -> pd.Series:
    """Rank `values` into equal parts, separately inside equal parts of `control`.

    The parts then differ in `values` but hardly in `control` (here: length of the history).
    """
    groups = pd.qcut(control, parts, labels=False)
    return values.groupby(groups).transform(lambda x: pd.qcut(x, parts, labels=False))


def film_table(
    users: pd.DataFrame, seen: dict[int, set[int]], candidates: set[int]
) -> pd.DataFrame:
    """Per film: users it could be shown to, users it was shown to, users who liked it, hits.

    `users` has the user as index and the columns `shown` (five films) and `liked`.
    """
    table = pd.DataFrame(
        0, index=sorted(candidates), columns=["available", "shown", "liked", "hits"]
    )
    for user_id, shown, liked in zip(users.index, users["shown"], users["liked"], strict=True):
        shown, liked = set(shown), set(liked)
        for column, films in {
            "available": candidates - seen[user_id],
            "shown": shown,
            "liked": liked,
            "hits": shown & liked,
        }.items():
            table.loc[list(films), column] += 1
    return table


def mean_with_interval(values: pd.Series) -> dict:
    """Average over users with a 95% bootstrap interval."""
    low, high = clustered_bootstrap(values.to_numpy(), np.ones(len(values)), np.arange(len(values)))
    return {"users": len(values), "mean": values.mean(), "low": low, "high": high}


def recall_with_interval(users: pd.DataFrame, films: set[int]) -> dict:
    """Of the likes that fell on `films`: the share that was in the five shown. Resamples users."""
    liked = [len(set(row) & films) for row in users["liked"]]
    hits = [
        len(set(a) & set(b) & films) for a, b in zip(users["shown"], users["liked"], strict=True)
    ]
    low, high = clustered_bootstrap(np.array(hits), np.array(liked), np.arange(len(users)))
    return {"recall": sum(hits) / sum(liked), "low": low, "high": high}
