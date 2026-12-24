"""When a visitor's star ratings start to count: hard switches and a gradual blend.

    score = (1 − w(n)) · favorites-only score + w(n) · star-ratings score

n is the number of ratings collaborative filtering can use. A hard switch is the special case
where w is 0 or 1, so every policy is the same formula. Both scores are the served hybrid's.
"""

from collections.abc import Iterable, Mapping

import numpy as np

from recsys.evaluation import explicit_ratings as er
from recsys.serving.scorer import HybridScorer


def rating_weight(policy: Mapping, n: np.ndarray) -> np.ndarray:
    """w(n), between 0 (favorites only) and 1 (star ratings only)."""
    n = np.asarray(n, dtype=float)
    match policy["kind"]:
        case "never":
            return np.zeros(n.shape)
        case "always":
            return np.ones(n.shape)
        case "hard":
            return (n >= policy["threshold"]).astype(float)
        case "linear":
            return np.minimum(1.0, n / policy["full_at"])
    raise ValueError(f"Unknown policy: {policy}")


def count_usable(scorer: HybridScorer, rated_title_ids: Iterable[str]) -> int:
    """Ratings that count toward a threshold: distinct titles that have a film vector."""
    titles = scorer.artifact.manifest["titles"]
    with_vector = {title["imdb_id"] for title in titles if title["rated"]}
    return len(with_vector & set(rated_title_ids))


def probabilities(scorer: HybridScorer, evidence: er.Evidence) -> np.ndarray:
    """users x films, always on the probability scale, so two of them can be averaged.

    `hybrid_scores` answers a visitor without evidence with the raw film bias. Here that row goes
    through the served curve of the bias model, which keeps its order.
    """
    scores = er.hybrid_scores(scorer, evidence)
    nothing = evidence.mf_weight.sum(axis=1) == 0
    bias = scorer.artifact.baseline_bias
    curve = scorer.artifact.manifest["calibration"]["bias"]
    z = (bias - bias.mean()) / bias.std()
    scores[nothing] = 1 / (1 + np.exp(-(curve["slope"] * z + curve["intercept"])))
    return scores


def blend(favorites: np.ndarray, ratings: np.ndarray, weight: np.ndarray) -> np.ndarray:
    return (1 - weight)[:, None] * favorites + weight[:, None] * ratings


def at_most(stars: np.ndarray, most: int, like: float, rng: np.random.Generator) -> np.ndarray:
    """Keep each visitor's `most` highest liked titles (ties at random); the rest become NaN."""
    keys = np.where(np.nan_to_num(stars, nan=-1) >= like, stars + rng.random(stars.shape) / 10, -1)
    rank = np.argsort(np.argsort(-keys, axis=1), axis=1)
    return np.where((rank < most) & (keys > 0), stars, np.nan)


def replaced_titles(
    before: np.ndarray, after: np.ndarray, shown_before: np.ndarray, shown_after: np.ndarray, k: int
) -> np.ndarray:
    """Per visitor: how many of the k titles one more rating replaced.

    The newly rated title leaves the list under every policy, so it is taken out of both lists.
    """
    one = er.top_k(before, shown_after | shown_before, k)
    two = er.top_k(after, shown_after, k)
    return k * (1 - er.shared_titles(one, two))


def judge_policy(cell: dict, short: dict, windows: dict, replaced: float, p: float, rules: dict):
    """Every rule of the config for one policy.

    cell: comparison with favorites in the judged cell, plus "against_shuffled" (NDCG@5).
    short: length -> NDCG@5 difference. windows: start -> {"visitors", "difference", "interval"}.
    p: Holm-adjusted.
    """
    limits, by_year = rules["criteria"], rules["window_rules"]
    counted = [w for w in windows.values() if w["visitors"] >= by_year["min_visitors"]]
    not_negative = [w["difference"] >= 0 for w in counted]
    worse = [w["interval"][1] < 0 for w in counted]
    both = {
        "short_histories": all(gap >= -limits["max_short_loss"] for gap in short.values()),
        "disliked": cell["disliked"]["difference"] <= limits["max_disliked_rise"],
        "stable_at_threshold": replaced <= limits["max_replaced_at_threshold"],
        "enough_windows": len(counted) >= by_year["min_counted_windows"],
        "no_window_worse": not (by_year["none_significantly_worse"] and any(worse)),
        "windows_agree": bool(counted)
        and sum(not_negative) / len(counted) >= by_year["min_share_not_negative"],
    }
    gain, low = cell["ndcg"]["difference"], cell["ndcg"]["interval"][0]
    personal = cell["personalization"]
    accurate = {
        "gain": gain >= limits["min_ndcg_gain"],
        "significant": gain > 0 and p < limits["alpha"],
    }
    more_personal = {
        "no_loss": low > -limits["max_ndcg_loss"],
        "personalization": personal["difference"] >= limits["min_personalization_gain"]
        and personal["interval"][0] > 0,
        "less_like_bias_list": cell["shared"]["interval"][1] < 0,
        "better_than_shuffled": cell["against_shuffled"]["interval"][0] > 0,
    }
    return {
        "holm_p": p,
        "both_routes": both,
        "more_accurate": accurate,
        "more_personal": more_personal,
        "passes_more_accurate": all(both.values()) and all(accurate.values()),
        "passes_more_personal": all(both.values()) and all(more_personal.values()),
    }
