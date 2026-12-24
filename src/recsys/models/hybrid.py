"""Hybrid recommender: collaborative filtering where there are ratings, content where not.

Components: MF (NumPy, converged), content (cosine), bias (b_i), popularity (liked count).

Step 1, normalize. For one user, every component's scores become z-scores, with the mean and
standard deviation over the films that have training ratings. Films without ratings (possibly
not released yet) never enter these statistics, so they cannot shift anyone's scores.

Step 2, calibrate. z -> P(liked) with one Platt curve per component (models/calibration.py).
Content has two: one for films with ratings, one for new films (0 ratings). New films are
watched far more often right after release, and only their own curve can know that.

Step 3, blend the probabilities. For user u (n_u training ratings) and film i (n_i ratings):

    P(u, i) = r_i · [ α · CF + (1 − α) · P_content ] + (1 − r_i) · P_content_new
    CF      = w_u · P_mf + (1 − w_u) · P_bias
    r_i     = n_i / (n_i + item_prior)       trust in the film's ratings
    w_u     = n_u / (n_u + user_prior)       trust in the user's taste vector

- Fixed hybrid: item_prior = user_prior = 0. Then r_i is 1 for any rated film and 0 for a new
  one, w_u = 1, and α is the only knob.
- Adaptive hybrid: a film moves smoothly from content to CF as ratings arrive (n_i =
  item_prior is the halfway point), and a user moves from "what everyone rates high" (bias) to
  their own taste vector.

Fallbacks: a user with no liked film has no content profile, so popularity takes the content
place for rated films and new films get the average new-film probability. A user with no
training ratings gets the `new_user_component` (bias or popularity) instead of everything.

Every score is a sum of named parts (`contributions`), so each recommendation can say how much
came from taste, from similarity and from the film being well liked by everyone.
"""

from dataclasses import dataclass, replace

import numpy as np
import pandas as pd

from recsys.models.base import ScoredItem
from recsys.models.bias import BiasBaseline
from recsys.models.calibration import PlattCalibrator
from recsys.models.content import ContentRecommender
from recsys.models.mf import MatrixFactorization
from recsys.models.popularity import PopularityRecommender

COMPONENTS = ("mf", "bias", "content", "popularity", "content_new")
NEW_FILM_MODES = ("own", "shared", "constant")


@dataclass(frozen=True)
class HybridWeights:
    cf_weight: float  # α
    item_prior: float = 0.0
    user_prior: float = 0.0
    use_mf: bool = True  # False: bias takes MF's place (ablation)
    # Score of a film with no ratings: "own" new-film curve, "shared" the curve of rated films
    # (no new-release boost), or "constant" (the boost alone, no content).
    new_films: str = "own"
    calibrated: bool = True  # False: per-user min-max scores instead of probabilities

    def __post_init__(self) -> None:
        if not 0 <= self.cf_weight <= 1 or self.item_prior < 0 or self.user_prior < 0:
            raise ValueError("cf_weight must be in [0, 1]; priors must be >= 0")
        if self.new_films not in NEW_FILM_MODES:
            raise ValueError(f"new_films must be one of {NEW_FILM_MODES}")

    def fixed(self) -> "HybridWeights":
        return replace(self, item_prior=0.0, user_prior=0.0)


def z_scores(scores: np.ndarray, rated: np.ndarray) -> np.ndarray:
    """One user's scores with mean 0 and deviation 1 over the films that have ratings."""
    spread = scores[rated].std()
    return (scores - scores[rated].mean()) / (spread if spread > 0 else 1.0)


class HybridComponents:
    """The four fitted models, asked for one user's normalized scores over the same films.

    Kept apart from the blend so several hybrids can share one fit.
    """

    def __init__(
        self,
        mf: MatrixFactorization,
        bias: BiasBaseline,
        content: ContentRecommender,
        popularity: PopularityRecommender,
    ) -> None:
        self.mf, self.bias, self.content, self.popularity = mf, bias, content, popularity
        self.movie_ids = np.sort(content.movie_ids)
        self._content_order = np.argsort(content.movie_ids)
        self.item_counts = np.zeros(len(self.movie_ids))
        self.user_counts: dict[int, int] = {}
        self._seen_by_user: dict[int, np.ndarray] = {}

    def fit(self, ratings: pd.DataFrame) -> None:
        for model in (self.mf, self.bias, self.content, self.popularity):
            model.fit(ratings)
        outside = set(ratings["movie_id"]) - set(self.movie_ids)
        if outside:
            raise ValueError(f"Rated films without a content vector: {outside}")
        films = pd.Index(self.movie_ids)
        rows = films.get_indexer(ratings["movie_id"])
        self.item_counts = np.bincount(rows, minlength=len(films)).astype(float)
        self.user_counts = ratings.groupby("user_id").size().to_dict()
        self._seen_by_user = {
            u: r.to_numpy() for u, r in pd.Series(rows).groupby(ratings["user_id"].to_numpy())
        }
        self._mf_rows = films.get_indexer(self.mf.movie_ids)
        self._bias_z = self.normalize(self.bias.item_bias.reindex(films).to_numpy())
        liked = ratings.loc[ratings["rating"] >= self.popularity.min_rating, "movie_id"]
        liked_counts = liked.value_counts().reindex(films, fill_value=0).to_numpy()
        # log: the step from 10 to 100 fans matters as much as from 100 to 1,000.
        self._popularity_z = self.normalize(np.log1p(liked_counts))

    def normalize(self, scores: np.ndarray) -> np.ndarray:
        """z-scores; mean and std come from films with training ratings only."""
        return z_scores(scores, self.item_counts > 0)

    def normalized_scores(self, user_id: int) -> dict[str, np.ndarray | None]:
        """Component -> z-scores over `movie_ids`. None = no opinion about this user.

        MF, bias and popularity are NaN / meaningless for films with no ratings; the blend
        gives them weight 0 there.
        """
        mf_z = content_z = None
        if user_id in self.user_counts:
            scores = np.full(len(self.movie_ids), np.nan)
            scores[self._mf_rows] = self.mf.scores(user_id)
            mf_z = self.normalize(scores)
        cosine = self.content.scores(user_id)
        if cosine is not None:
            content_z = self.normalize(cosine[self._content_order])
        return {
            "mf": mf_z,
            "bias": self._bias_z,
            "content": content_z,
            "popularity": self._popularity_z,
        }

    def seen_rows(self, user_id: int) -> np.ndarray:
        return self._seen_by_user.get(user_id, np.array([], dtype=int))


class HybridRecommender:
    def __init__(
        self,
        components: HybridComponents,
        calibrators: dict[str, PlattCalibrator],
        weights: HybridWeights,
        new_user_component: str = "bias",
    ) -> None:
        if set(calibrators) != set(COMPONENTS):
            raise ValueError(f"Need one calibrator for each of {COMPONENTS}")
        if new_user_component not in ("bias", "popularity"):
            raise ValueError("new_user_component must be 'bias' or 'popularity'")
        self.components = components
        self.calibrators = calibrators
        self.weights = weights
        self.new_user_component = new_user_component

    def fit(self, ratings: pd.DataFrame) -> None:
        self.components.fit(ratings)

    def contributions(self, user_id: int) -> pd.DataFrame:
        """Film x component table; each row sums to the film's hybrid score."""
        z = self.components.normalized_scores(user_id)
        parts = blend(
            z,
            self.components.item_counts,
            self.components.user_counts.get(user_id, 0),
            self.calibrators,
            self.weights,
            self.new_user_component,
        )
        return pd.DataFrame(parts, index=self.components.movie_ids)

    def recommend(self, user_id: int, k: int) -> list[ScoredItem]:
        """Top k unseen films (ties: lower movie_id first). Ranks new films too."""
        scores = self.contributions(user_id).to_numpy().sum(axis=1)
        scores[self.components.seen_rows(user_id)] = -np.inf
        order = np.argsort(-scores, kind="stable")[:k]  # movie_ids are sorted
        return [
            ScoredItem(movie_id=int(self.components.movie_ids[row]), score=float(scores[row]))
            for row in order
            if np.isfinite(scores[row])
        ]


def blend(
    z: dict[str, np.ndarray | None],
    item_counts: np.ndarray,
    user_count: float | np.ndarray,
    calibrators: dict[str, PlattCalibrator],
    weights: HybridWeights,
    new_user_component: str = "bias",
) -> dict[str, np.ndarray]:
    """The formula of the module docstring: component -> its part of every film's score.

    Works on one user (arrays over films) and on many requests at once (requests x films,
    with `user_count` of shape requests x 1), which is how the tuning script uses it.
    """
    rated = item_counts > 0
    trust_item = np.where(rated, item_counts / (item_counts + weights.item_prior + ~rated), 0.0)
    scale = calibrators if weights.calibrated else _min_max_scales(z, rated)

    def part(component: str, weight: np.ndarray | float, scores: np.ndarray) -> np.ndarray:
        # Weight 0 must win over NaN (a film the component cannot score).
        weight = np.broadcast_to(weight, scores.shape)
        safe = np.where(weight > 0, scores, 0.0)
        return weight * scale[component](safe)

    if z["mf"] is None:  # new user: no taste vector, no profile
        parts = {new_user_component: part(new_user_component, trust_item, z[new_user_component])}
        return parts | {"content_new": (1 - trust_item) * calibrators["content_new"](0.0)}

    alpha = weights.cf_weight
    trust_user = user_count / (user_count + weights.user_prior) if weights.use_mf else 0.0
    similar = "popularity" if z["content"] is None else "content"
    parts = {
        "mf": part("mf", trust_item * alpha * trust_user, z["mf"]),
        "bias": part(
            "bias", trust_item * alpha * (1 - trust_user), np.broadcast_to(z["bias"], z["mf"].shape)
        ),
        similar: part(
            similar, trust_item * (1 - alpha), np.broadcast_to(z[similar], z["mf"].shape)
        ),
    }
    if z["content"] is None or weights.new_films == "constant":
        new_film = calibrators["content_new"](np.zeros(z["mf"].shape))
    else:
        curve = "content_new" if weights.new_films == "own" and weights.calibrated else "content"
        new_film = scale[curve](z["content"])
    return parts | {"content_new": (1 - trust_item) * new_film}


def _min_max_scales(z: dict, rated: np.ndarray) -> dict:
    """The uncalibrated alternative: map each component to [0, 1] over the rated films."""

    def scale_for(scores: np.ndarray):
        low = np.nanmin(np.where(rated, scores, np.nan), axis=-1, keepdims=True)
        high = np.nanmax(np.where(rated, scores, np.nan), axis=-1, keepdims=True)
        return lambda values: (values - low) / np.where(high > low, high - low, 1.0)

    return {name: scale_for(scores) for name, scores in z.items() if scores is not None}
