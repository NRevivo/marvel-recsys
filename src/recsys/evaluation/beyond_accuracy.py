"""What accuracy metrics do not see: is the list personal, varied, and more than the hits?

`lists` is a users x K table of title rows: lists[u] is what user u is shown. Every function
works on the same table, so models can be compared on exactly the same users.

    personalization   mean Jaccard distance between the lists of two different users,
                      1 − |A ∩ B| / |A ∪ B|. 0 = everyone gets the same titles.
    diversity         mean 1 − cosine over the pairs inside one list (content vectors).
                      0 = five titles with the same characters, 1 = nothing in common.
    coverage          share of the candidate titles shown to at least one user.
    novelty           mean −log2(share of training users who rated the title), in bits.
                      A title half the users know is 1 bit, one in 32 users is 5 bits.
    exposure          share of the users who are shown each title.

None of them says whether the list is good. Random lists win on most, so read them next to
NDCG.
"""

import numpy as np


def jaccard_distances(lists: np.ndarray, num_titles: int) -> np.ndarray:
    """Users x users distances. Lists must hold K different titles each."""
    shown = np.zeros((len(lists), num_titles))
    np.put_along_axis(shown, lists, 1.0, axis=1)
    shared = shown @ shown.T
    return 1 - shared / (2 * lists.shape[1] - shared)


def mean_pairwise(distances: np.ndarray, weights: np.ndarray | None = None) -> float:
    """Mean over pairs of different users; `weights` = times each user is in a resample."""
    w = np.ones(len(distances)) if weights is None else weights
    pairs = w.sum() ** 2 - (w**2).sum()
    # A user drawn twice is not a pair: the diagonal is 0 and is not counted either.
    return float(w @ distances @ w / pairs)


def intra_list_diversity(lists: np.ndarray, unit_vectors: np.ndarray) -> np.ndarray:
    """One value per user."""
    k = lists.shape[1]
    vectors = unit_vectors[lists]
    cosines = vectors @ vectors.transpose(0, 2, 1)
    first, second = np.triu_indices(k, 1)
    return (1 - cosines[:, first, second]).mean(axis=1)


def novelty(lists: np.ndarray, rated_share: np.ndarray) -> np.ndarray:
    """One value per user, in bits. `rated_share`: share of training users per title."""
    return -np.log2(rated_share[lists]).mean(axis=1)


def exposure(lists: np.ndarray, num_titles: int) -> np.ndarray:
    return np.bincount(lists.ravel(), minlength=num_titles) / len(lists)


def coverage(lists: np.ndarray, num_titles: int) -> float:
    return len(np.unique(lists)) / num_titles


def gini(values: np.ndarray) -> float:
    """Inequality of the exposure: 0 = every title shown equally often, near 1 = a few take all."""
    x = np.sort(values)
    n = len(x)
    return float((2 * np.arange(1, n + 1) - n - 1) @ x / (n * x.sum()))


def clustered_interval(statistic, num_users: int, resamples: int, seed: int) -> list[float]:
    """95% bootstrap interval; `statistic(weights)` gets how often each user was drawn."""
    rng = np.random.default_rng(seed)
    draws = rng.multinomial(num_users, np.full(num_users, 1 / num_users), size=resamples)
    values = [statistic(weights.astype(float)) for weights in draws]
    return [float(v) for v in np.percentile(values, [2.5, 97.5])]
