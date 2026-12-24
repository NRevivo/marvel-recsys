"""Recommendations for a visitor known only by the titles they picked.

The model is the fixed hybrid (models/hybrid.py). For a title i with training ratings:

    P(i) = α · σ(a_mf · z_mf(i) + b_mf)  +  (1 − α) · σ(a_c · z_content(i) + b_c)

z is the score minus its mean, divided by its standard deviation, over the rated titles.

Fold-in. The visitor was not in the training data, so they have no taste vector. The film
vectors stay frozen and one small ridge system gives the visitor's vector. It is the same
equation ALS solves for every training user, so nothing is retrained:

    (Σ_i z_i z_iᵀ + n·Λ) [p; b] = Σ_i (r_i − μ − b_i) z_i,     z_i = [q_i, 1]

with n rated picks and Λ = diag(λ_f, …, λ_f, λ_b). A pick counts as a 5-star rating, as in the
onboarding simulation (scripts/evaluate_picks.py).

What each kind of selection gets (`Scenario`):

    NO_PICKS      nothing known. Rated titles in the order of the bias baseline: best rated
                  first, the same for everyone.
    RATED_ONLY    the full hybrid.
    MIXED         the full hybrid. Only rated picks enter the fold-in; all picks enter the
                  content profile.
    UNRATED_ONLY  no pick has ratings, so there is no taste vector. The bias baseline takes the
                  place of MF and content is the only personal signal (same α).

Titles without ratings (series, films newer than the training data) are never mixed into the
main list. The offline model scores a new film with a curve that says "just released, so
probably watched soon", which is wrong for a series or a film from years ago. They come back
as a separate list, ordered by content similarity to the picks.
"""

from collections.abc import Collection, Iterable
from dataclasses import dataclass
from enum import StrEnum

import numpy as np

from recsys.serving.artifact import ArtifactError, ModelArtifact


class UnknownTitleError(ValueError):
    """A picked or hidden id is not in the catalog."""

    def __init__(self, title_ids: list[str]) -> None:
        super().__init__(f"Unknown title ids: {title_ids}")
        self.title_ids = title_ids


class Scenario(StrEnum):
    NO_PICKS = "no_picks"
    RATED_ONLY = "rated_only"
    UNRATED_ONLY = "unrated_only"
    MIXED = "mixed"


@dataclass(frozen=True)
class RankedTitle:
    title_id: str
    score: float  # P(liked), the sum of `parts`
    parts: dict[str, float]  # component ("mf", "bias", "content") -> its share of the score


@dataclass(frozen=True)
class SimilarTitle:
    title_id: str
    similarity: float  # cosine with the profile; NOT comparable with RankedTitle.score


@dataclass(frozen=True)
class Recommendations:
    scenario: Scenario
    ranked: list[RankedTitle]  # titles with ratings
    unrated: list[SimilarTitle]  # titles without ratings, content only


class HybridScorer:
    """Stateless after construction: safe to share between requests."""

    def __init__(self, artifact: ModelArtifact) -> None:
        model = artifact.manifest["model"]
        if model["name"] != "fixed_hybrid" or model["new_user_component"] != "bias":
            raise ArtifactError("This scorer serves only the fixed hybrid with the bias fallback")
        self.artifact = artifact
        self.cf_weight = float(model["cf_weight"])
        self.pick_rating = float(model["pick_rating"])
        self.global_mean = float(model["mf"]["global_mean"])
        k = model["mf"]["n_factors"]
        self._penalty = np.diag([model["mf"]["factor_reg"]] * k + [model["mf"]["bias_reg"]])
        self._curves = {
            name: (curve["slope"], curve["intercept"])
            for name, curve in artifact.manifest["calibration"].items()
        }
        self._title_ids = artifact.title_ids
        self._row_of = {title_id: row for row, title_id in enumerate(self._title_ids)}
        self._z = np.hstack([artifact.item_factors, np.ones((artifact.num_rated, 1))])
        self._bias_part = self._probability("bias", standardize(artifact.baseline_bias))

    # ------------------------------------------------------------------------------ public
    def recommend(
        self, picks: Iterable[str], k: int = 10, hidden: Iterable[str] = ()
    ) -> Recommendations:
        """Top k titles for these picks. Picks and `hidden` titles are never returned.

        `hidden` ("not for me") only removes titles: its effect as a negative rating was never
        measured, so it does not touch the scores.
        """
        if k < 1:
            raise ValueError("k must be at least 1")
        pick_rows, hidden_rows = self._rows(picks), self._rows(hidden)
        rated_picks = pick_rows[pick_rows < self.artifact.num_rated]
        scenario = _scenario(len(pick_rows), len(rated_picks))

        user_vector = None
        if len(rated_picks):
            user_vector, _ = self.fold_in(rated_picks, np.full(len(rated_picks), self.pick_rating))
        similarity = self.similarity(pick_rows) if len(pick_rows) else None
        parts = self.score_parts(user_vector, similarity)
        excluded = set(pick_rows.tolist()) | set(hidden_rows.tolist())
        return Recommendations(
            scenario=scenario,
            ranked=self._top_rated(parts, excluded, k),
            unrated=self._top_unrated(similarity, excluded, k),
        )

    # ------------------------------------------------------------------- the model, in steps
    def fold_in(self, rows: np.ndarray, ratings: np.ndarray) -> tuple[np.ndarray, float]:
        """(taste vector p, user bias b) for ratings of rated titles; film vectors frozen."""
        if len(rows) == 0:
            raise ValueError("Fold-in needs at least one rated title")
        z = self._z[rows]
        target = ratings - self.global_mean - self.artifact.mf_item_bias[rows]
        solution = np.linalg.solve(z.T @ z + len(rows) * self._penalty, z.T @ target)
        return solution[:-1], float(solution[-1])

    def similarity(self, rows: np.ndarray) -> np.ndarray:
        """Cosine of every title with the mean content vector of `rows`."""
        content = self.artifact.content
        profile = content[rows].mean(axis=0)
        length = np.linalg.norm(profile)
        return content @ (profile / length) if length > 0 else np.zeros(len(content))

    def score_parts(
        self, user_vector: np.ndarray | None, similarity: np.ndarray | None
    ) -> dict[str, np.ndarray]:
        """Component -> its part of every rated title's score. The parts add up to the score."""
        if similarity is None:  # nothing known about the visitor
            return {"bias": self._bias_part}
        content = self._probability("content", standardize(similarity[: self.artifact.num_rated]))
        content_part = (1 - self.cf_weight) * content
        if user_vector is None:
            return {"bias": self.cf_weight * self._bias_part, "content": content_part}
        # The user bias b is the same for every title, so standardizing would remove it anyway.
        stars = self.global_mean + self.artifact.mf_item_bias
        stars = stars + self.artifact.item_factors @ user_vector
        mf = self._probability("mf", standardize(stars))
        return {"mf": self.cf_weight * mf, "content": content_part}

    # ----------------------------------------------------------------------------- helpers
    def _probability(self, component: str, z: np.ndarray) -> np.ndarray:
        slope, intercept = self._curves[component]
        return 1.0 / (1.0 + np.exp(-(slope * z + intercept)))

    def _rows(self, title_ids: Iterable[str]) -> np.ndarray:
        """Sorted unique rows, so the order and repeats of the picks never matter."""
        title_ids = list(title_ids)
        unknown = sorted({str(t) for t in title_ids if t not in self._row_of})
        if unknown:
            raise UnknownTitleError(unknown)
        return np.array(sorted({self._row_of[t] for t in title_ids}), dtype=int)

    def _top_rated(
        self, parts: dict[str, np.ndarray], excluded: Collection[int], k: int
    ) -> list[RankedTitle]:
        scores = sum(parts.values())
        order = np.argsort(-scores, kind="stable")  # ties: lower row first, as offline
        rows = [int(row) for row in order if int(row) not in excluded][:k]
        return [
            RankedTitle(
                title_id=self._title_ids[row],
                score=float(scores[row]),
                parts={name: float(part[row]) for name, part in parts.items()},
            )
            for row in rows
        ]

    def _top_unrated(
        self, similarity: np.ndarray | None, excluded: Collection[int], k: int
    ) -> list[SimilarTitle]:
        """Empty without picks. Titles that share nothing with the picks are left out."""
        if similarity is None:
            return []
        rows = [
            int(row)
            for row in np.argsort(-similarity, kind="stable")
            if row >= self.artifact.num_rated and int(row) not in excluded and similarity[row] > 0
        ]
        return [SimilarTitle(self._title_ids[row], float(similarity[row])) for row in rows[:k]]


def standardize(scores: np.ndarray) -> np.ndarray:
    """Mean 0, deviation 1; all zeros when every score is equal."""
    spread = scores.std()
    return (scores - scores.mean()) / (spread if spread > 0 else 1.0)


def _scenario(num_picks: int, num_rated_picks: int) -> Scenario:
    if num_picks == 0:
        return Scenario.NO_PICKS
    if num_rated_picks == 0:
        return Scenario.UNRATED_ONLY
    return Scenario.RATED_ONLY if num_rated_picks == num_picks else Scenario.MIXED
