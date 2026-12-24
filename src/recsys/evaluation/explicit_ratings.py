"""Simulated visitors who reveal some of their real ratings, and ways to use those ratings.

Everything is a users x films table (films = the rated titles, in the artifact's row order), so
a whole cohort is scored at once with the frozen numbers of one artifact. No model is trained.

An arm turns the revealed titles into `Evidence`, the input of the two personal parts of the
served hybrid:

    MF       (Σ_i w_i z_i z_iᵀ + n·Λ) [p; b] = Σ_i w_i (r_i − μ − b_i) z_i,   n = Σ_i w_i
             The served fold-in (serving/scorer.py) with weights: w_i = 2 counts a title twice.
    content  cosine of every film with Σ_i c_i x_i, where c_i may be negative.

The rest of the hybrid (α, curves, z-scores) is the scorer's own.
"""

from dataclasses import dataclass

import numpy as np

from recsys.serving.scorer import HybridScorer


@dataclass(frozen=True)
class Visitors:
    """The people of one window. NaN = not rated."""

    user_ids: np.ndarray
    past: np.ndarray  # users x films: stars before the window
    later: np.ndarray  # users x films: stars inside the window

    @property
    def num_past(self) -> np.ndarray:
        return (~np.isnan(self.past)).sum(axis=1)


@dataclass(frozen=True)
class Evidence:
    """users x films. A title with weight 0 is not used."""

    mf_weight: np.ndarray
    mf_stars: np.ndarray
    content_weight: np.ndarray


@dataclass(frozen=True)
class Levels:
    """Which stars mean what, and what "liked" and "disliked" are worth in training ratings."""

    like: float
    dislike: float
    favorite: float
    mean_liked: float
    mean_disliked: float


def reveal(past: np.ndarray, lengths: list[int], rng: np.random.Generator) -> dict:
    """length -> users x films mask of the revealed titles, one random order per user.

    Nested: the 3 titles contain the 1 title. A user with fewer ratings gets an empty row.
    """
    rated = ~np.isnan(past)
    keys = np.where(rated, rng.random(past.shape), np.inf)
    rank = np.argsort(np.argsort(keys, axis=1), axis=1)
    enough = rated.sum(axis=1)[:, None]
    return {h: rated & (rank < h) & (enough >= h) for h in lengths}


def shuffle_stars(stars: np.ndarray, shown: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """The control: every user keeps their stars, but on other titles among those shown."""
    out = np.full(stars.shape, np.nan)
    for user in range(len(stars)):
        columns = np.flatnonzero(shown[user])
        out[user, columns] = stars[user, rng.permutation(columns)]
    return out


# ------------------------------------------------------------------------------------- arms
def favorites(stars: np.ndarray, levels: Levels, from_stars: float | None = None) -> Evidence:
    """As served: a liked title is 5 stars, every other title is only hidden."""
    liked = _at_least(stars, levels.like if from_stars is None else from_stars)
    return Evidence(liked, np.full(stars.shape, 5.0), liked)


def liked_real(stars: np.ndarray, levels: Levels) -> Evidence:
    liked = _at_least(stars, levels.like)
    return Evidence(liked, stars, liked)


def ratings(stars: np.ndarray, levels: Levels) -> Evidence:
    return Evidence((~np.isnan(stars)).astype(float), stars, _at_least(stars, levels.like))


def posneg(stars: np.ndarray, levels: Levels, beta: float) -> Evidence:
    liked = _at_least(stars, levels.like)
    disliked = np.nan_to_num(stars, nan=np.inf) <= levels.dislike
    values = np.where(liked > 0, levels.mean_liked, levels.mean_disliked)
    content = _share(liked) - beta * _share(disliked.astype(float))
    return Evidence(liked + disliked, values, content)


def combined(
    stars: np.ndarray, levels: Levels, weight: float, from_stars: float | None = None
) -> Evidence:
    is_favorite = _at_least(stars, levels.favorite if from_stars is None else from_stars)
    times = 1 + (weight - 1) * is_favorite
    base = ratings(stars, levels)
    return Evidence(base.mf_weight * times, stars, base.content_weight * times)


def _at_least(stars: np.ndarray, limit: float) -> np.ndarray:
    return (np.nan_to_num(stars, nan=-np.inf) >= limit).astype(float)


def _share(chosen: np.ndarray) -> np.ndarray:
    return chosen / np.maximum(chosen.sum(axis=1, keepdims=True), 1)


# ---------------------------------------------------------------------------------- scoring
def fold_in(scorer: HybridScorer, evidence: Evidence) -> np.ndarray:
    """users x films taste term q_i·p. Zero for a user without rated evidence."""
    a = scorer.artifact
    weight = evidence.mf_weight
    z = np.hstack([a.item_factors, np.ones((a.num_rated, 1))])
    size = z.shape[1]
    mf = a.manifest["model"]["mf"]
    penalty = np.diag([mf["factor_reg"]] * (size - 1) + [mf["bias_reg"]])
    surprise = np.where(weight > 0, evidence.mf_stars - scorer.global_mean - a.mf_item_bias, 0.0)
    products = (z[:, :, None] * z[:, None, :]).reshape(len(z), -1)
    left = (weight @ products).reshape(-1, size, size)
    n = weight.sum(axis=1)
    left += np.maximum(n, 1)[:, None, None] * penalty
    right = (weight * surprise) @ z
    solution = np.linalg.solve(left, right[:, :, None])[:, :, 0]
    return solution[:, :-1] @ a.item_factors.T


def standardized_parts(scorer: HybridScorer, evidence: Evidence) -> tuple[np.ndarray, np.ndarray]:
    """(z of MF, z of content), users x films, before the calibration curves."""
    a = scorer.artifact
    content = a.content[: a.num_rated]
    profile = evidence.content_weight @ content
    length = np.linalg.norm(profile, axis=1, keepdims=True)
    cosine = (profile / np.where(length > 0, length, 1)) @ content.T
    return _z(a.mf_item_bias + fold_in(scorer, evidence)), _z(cosine)


def hybrid_scores(scorer: HybridScorer, evidence: Evidence, curves: dict | None = None):
    """users x films. The served formula; `curves` replaces the served mf and content curves."""
    z_mf, z_content = standardized_parts(scorer, evidence)
    if curves is None:
        served = scorer.artifact.manifest["calibration"]
        curves = {name: (c["slope"], c["intercept"]) for name, c in served.items()}
    alpha = scorer.cf_weight
    scores = alpha * _curve(curves["mf"], z_mf) + (1 - alpha) * _curve(curves["content"], z_content)
    # Nothing usable was revealed: the app answers with the bias list.
    nothing = evidence.mf_weight.sum(axis=1) == 0
    scores[nothing] = scorer.artifact.baseline_bias
    return scores


def _z(values: np.ndarray) -> np.ndarray:
    spread = values.std(axis=1, keepdims=True)
    # A constant row can have a spread of 1e-17 instead of 0.
    return (values - values.mean(axis=1, keepdims=True)) / np.where(spread > 1e-12, spread, 1.0)


def _curve(curve: tuple[float, float], z: np.ndarray) -> np.ndarray:
    return 1 / (1 + np.exp(-(curve[0] * z + curve[1])))


def top_k(scores: np.ndarray, excluded: np.ndarray, k: int) -> np.ndarray:
    """users x k film rows. Ties: the lower row first, as in the server."""
    return np.argsort(-np.where(excluded, -np.inf, scores), axis=1, kind="stable")[:, :k]


# ---------------------------------------------------------------------------------- metrics
def judge(visitors: Visitors, scores: np.ndarray, shown: np.ndarray, like: float, k: int) -> dict:
    """Per user: NDCG@k and recall@k against what they liked in the window.

    Every film rated before the window is taken out of the list, as in all earlier tables: the
    data cannot say whether the visitor would want to see it again.
    """
    top = top_k(scores, ~np.isnan(visitors.past) | shown, k)
    liked = _at_least(visitors.later, like)
    hits = np.take_along_axis(liked, top, axis=1)
    discounts = 1 / np.log2(np.arange(2, k + 2))
    num_liked = liked.sum(axis=1).astype(int)
    if num_liked.min() < 1:
        raise ValueError("Every judged visitor needs a liked film in the window")
    ideal = np.cumsum(discounts)[np.minimum(num_liked, k) - 1]
    return {"ndcg": hits @ discounts / ideal, "recall": hits.sum(axis=1) / num_liked}


def known_opinions(visitors: Visitors, lists: np.ndarray, dislike: float) -> dict:
    """Per user: how many shown films they really rated (hidden from the arm), and disliked.

    Their other earlier ratings and those of the window both count.
    """
    stars = np.where(np.isnan(visitors.past), visitors.later, visitors.past)
    of_list = np.take_along_axis(stars, lists, axis=1)
    known = ~np.isnan(of_list)
    return {
        "known": known.sum(axis=1).astype(float),
        "disliked": (known & (np.nan_to_num(of_list, nan=9) <= dislike)).sum(axis=1).astype(float),
    }


def shared_titles(lists: np.ndarray, others: np.ndarray) -> np.ndarray:
    """Per user: share of the list that is also in the other list."""
    return (lists[:, :, None] == others[:, None, :]).any(axis=2).mean(axis=1)


# ------------------------------------------------------------------------------- statistics
def holm(p_values: dict[str, float]) -> dict[str, float]:
    """Adjusted p-values of a family of comparisons (step-down Bonferroni)."""
    adjusted, largest = {}, 0.0
    ordered = sorted(p_values, key=p_values.get)
    for position, name in enumerate(ordered):
        largest = max(largest, min(1.0, (len(ordered) - position) * p_values[name]))
        adjusted[name] = largest
    return adjusted


class PairedBootstrap:
    """Resamples whole users; every statistic sees the same resamples.

    `groups`: one user id per row. A user with a row in two windows keeps or loses both.
    """

    def __init__(self, groups: np.ndarray, resamples: int, seed: int) -> None:
        users, self._row_user = np.unique(groups, return_inverse=True)
        rng, share = np.random.default_rng(seed), np.full(len(users), 1 / len(users))
        self._drawn = rng.multinomial(len(users), share, size=resamples).astype(np.float32)

    def row_weights(self, resample: int) -> np.ndarray:
        return self._drawn[resample][self._row_user].astype(float)

    def __len__(self) -> int:
        return len(self._drawn)

    def ratio(self, top: np.ndarray, bottom: np.ndarray) -> np.ndarray:
        """Σ top / Σ bottom of every resample."""
        size = self._drawn.shape[1]
        tops = np.bincount(self._row_user, weights=top, minlength=size)
        bottoms = np.bincount(self._row_user, weights=bottom, minlength=size)
        return (self._drawn @ tops) / (self._drawn @ bottoms)

    def mean(self, values: np.ndarray) -> np.ndarray:
        return self.ratio(values, np.ones(len(values)))


def interval(samples: np.ndarray) -> list[float]:
    return [float(v) for v in np.percentile(samples, [2.5, 97.5])]


def p_value(samples: np.ndarray) -> float:
    """Two-sided bootstrap p-value of "the difference is 0"."""
    tail = min((samples <= 0).mean(), (samples >= 0).mean())
    return float(min(1.0, 2 * max(tail, 1 / len(samples))))


# ------------------------------------------------------------------------------------- rules
def judge_arms(against_base: dict, short: dict, against_control: dict, criteria: dict) -> dict:
    """The rules of the config. Each argument: arm -> comparison(s)."""
    adjusted = holm({arm: c["ndcg"]["p"] for arm, c in against_base.items()})
    verdicts = {}
    for arm, base in against_base.items():
        gain, low = base["ndcg"]["difference"], base["ndcg"]["interval"][0]
        personal = base["personalization"]
        safe = {
            "short_histories": all(
                c["ndcg"]["difference"] >= -criteria["max_short_loss"] for c in short[arm].values()
            ),
            "disliked": base["disliked"]["difference"] <= criteria["max_disliked_rise"],
        }
        accurate = {
            "gain": gain >= criteria["min_ndcg_gain"],
            "significant": gain > 0 and adjusted[arm] < criteria["alpha"],
        }
        more_personal = {
            "no_loss": low > -criteria["max_ndcg_loss"],
            "personalization": personal["difference"] >= criteria["min_personalization_gain"]
            and personal["interval"][0] > 0,
            "less_like_bias_list": base["shared"]["interval"][1] < 0,
            "better_than_shuffled": against_control[arm]["ndcg"]["interval"][0] > 0,
        }
        verdicts[arm] = {
            "holm_p": adjusted[arm],
            "both_routes": safe, "more_accurate": accurate, "more_personal": more_personal,
            "passes_more_accurate": all(safe.values()) and all(accurate.values()),
            "passes_more_personal": all(safe.values()) and all(more_personal.values()),
        }  # fmt: skip
    return verdicts
