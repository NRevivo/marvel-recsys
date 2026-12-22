"""Ranking metrics for one user's recommendation list, with binary relevance.

`recommended` is the ranked list of film ids (best first); `relevant` is the set of films
the user liked in the evaluation period (rating >= 4). Only the first k recommendations count.
"""

import math
from collections.abc import Sequence


def precision_at_k(recommended: Sequence[int], relevant: set[int], k: int) -> float:
    """Share of the top k that are relevant. Divides by k even if fewer were recommended."""
    return _num_hits(recommended, relevant, k) / k


def recall_at_k(recommended: Sequence[int], relevant: set[int], k: int) -> float:
    """Share of the relevant films found in the top k.

    Note: a user with 12 relevant films can reach at most 5/12 at k=5. That is the standard
    definition; NDCG below is the metric that is fair to such users.
    """
    if not relevant:
        raise ValueError("recall is undefined for a user with no relevant films")
    return _num_hits(recommended, relevant, k) / len(relevant)


def ndcg_at_k(recommended: Sequence[int], relevant: set[int], k: int) -> float:
    """Normalized discounted cumulative gain.

    DCG  = sum over hits at rank r (1-based) of 1 / log2(r + 1): a hit at rank 1 counts 1,
           at rank 2 counts 0.63, at rank 5 counts 0.39.
    IDCG = the DCG of a perfect list: all relevant films first (at most k of them).
    NDCG = DCG / IDCG, from 0 (no hits) to 1 (perfect order).
    """
    if not relevant:
        raise ValueError("NDCG is undefined for a user with no relevant films")
    dcg = sum(
        _discount(rank)
        for rank, movie_id in enumerate(recommended[:k], start=1)
        if movie_id in relevant
    )
    ideal_hits = min(len(relevant), k)
    idcg = sum(_discount(rank) for rank in range(1, ideal_hits + 1))
    return dcg / idcg


def _num_hits(recommended: Sequence[int], relevant: set[int], k: int) -> int:
    return sum(1 for movie_id in recommended[:k] if movie_id in relevant)


def _discount(rank: int) -> float:
    return 1 / math.log2(rank + 1)


def rmse(predicted: Sequence[float], actual: Sequence[float]) -> float:
    """Root mean squared error: sqrt(mean((predicted - actual)^2)). Big misses count extra."""
    _check_same_length(predicted, actual)
    return math.sqrt(
        sum((p - a) ** 2 for p, a in zip(predicted, actual, strict=True)) / len(actual)
    )


def mae(predicted: Sequence[float], actual: Sequence[float]) -> float:
    """Mean absolute error: mean(|predicted - actual|), in stars."""
    _check_same_length(predicted, actual)
    return sum(abs(p - a) for p, a in zip(predicted, actual, strict=True)) / len(actual)


def _check_same_length(predicted: Sequence[float], actual: Sequence[float]) -> None:
    if len(predicted) != len(actual) or len(actual) == 0:
        raise ValueError("predicted and actual must be non-empty and the same length")
