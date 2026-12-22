"""Item-based collaborative filtering on bias residuals ("people who liked X also liked Y").

1. Baseline. Fit the bias baseline b_ui = μ + b_u + b_i. The residual z_ui = r_ui − b_ui is
   what is left of a rating after "how good is the film" and "how generous is the user":
   z > 0 means user u liked film i MORE than expected.

2. Similarity between films i and j, over U_ij = users who rated BOTH (co-raters):

       sim(i, j) = Σ_{u∈U_ij} z_ui z_uj / ( sqrt(Σ_{u∈U_ij} z_ui²) · sqrt(Σ_{u∈U_ij} z_uj²) )

   A missing rating is missing, not a zero rating: sums run over co-raters only. In the
   numerator that happens by itself (a missing z is stored as nothing in the sparse matrix,
   so the product is 0). The norms are the subtle part: they must also be restricted to
   U_ij, otherwise a film's residuals from users who never saw the other film would shrink
   the similarity. This is cosine on residuals, also called adjusted cosine.

3. Reliability. With n_ij = |U_ij|:
   - pairs with n_ij < min_support get similarity 0 (too few shared users to trust);
   - shrinkage: sim'(i, j) = n_ij / (n_ij + shrinkage) · sim(i, j). Two films with 5 shared
     users and cosine 0.9 are less believable than two with 5,000 and cosine 0.6.

4. Prediction for user u and film i, with N_k(i; u) = the k films most similar to i that u
   rated (eligible: similarity > 0, see below):

       r̂_ui = b_ui + Σ_{j∈N_k} sim(i, j) · z_uj / Σ_{j∈N_k} |sim(i, j)|

   "Start from the baseline; move up if the similar films the user rated were liked more
   than expected, down if less."

Negative similarities are NOT used as neighbors (`use_negative=False`). A negative similarity
says "users who liked j more than expected liked i less", which is weaker evidence and, with
few neighbors, can flip a prediction on one noisy pair. The denominator keeps the absolute
value so the option can be turned on and the formula stays a weighted average.

Fallback: when u rated no eligible neighbor of i (or i or u has no training rating), the
neighbor term is 0 and the prediction is the bias baseline. `fallback_share` reports how often
that happened. A denominator below 1e-12 counts as no neighbor (no division by ~0).

Ranking: films with a training rating, ordered by r̂_ui (ties: lower movie_id first). The
ranking score is not clipped (clipping would create ties at 5.0); `predict` is used for RMSE
and the evaluator clips it to the rating scale. Films with no training rating are not ranked:
like the bias model, this model has learned nothing about them.
"""

import numpy as np
import pandas as pd
from scipy import sparse

from recsys.models.base import ScoredItem
from recsys.models.bias import BiasBaseline

MIN_DENOMINATOR = 1e-12


class ItemKNN:
    def __init__(
        self,
        baseline: BiasBaseline,
        k_neighbors: int = 20,
        min_support: int = 1,
        shrinkage: float = 0.0,
        use_negative: bool = False,
    ) -> None:
        if k_neighbors < 1 or min_support < 1 or shrinkage < 0:
            raise ValueError("need k_neighbors >= 1, min_support >= 1, shrinkage >= 0")
        self.baseline = baseline
        self.k_neighbors = k_neighbors
        self.min_support = min_support
        self.shrinkage = shrinkage
        self.use_negative = use_negative
        self.movie_ids = np.array([], dtype=int)
        self.similarity = np.zeros((0, 0))  # films x films, final (after support, shrinkage)
        self.support = np.zeros((0, 0), dtype=int)  # n_ij: number of co-raters
        self.fallback_share = 0.0  # share of the last `predict` pairs with no neighbor
        self._scored = 0  # (user, film) scores computed in `recommend` since `fit`
        self._with_neighbor = 0  # ... of which had at least one neighbor
        self._row_of_movie: dict[int, int] = {}
        self._user_rows: dict[int, np.ndarray] = {}  # film rows the user rated
        self._user_residuals: dict[int, np.ndarray] = {}  # z_uj for those films

    def fit(self, ratings: pd.DataFrame) -> None:
        self._scored = self._with_neighbor = 0
        self._user_rows, self._user_residuals = {}, {}
        self.baseline.fit(ratings)
        residuals = ratings["rating"].to_numpy(dtype=float) - self.baseline.predict(
            ratings["user_id"], ratings["movie_id"]
        )

        self.movie_ids = np.sort(ratings["movie_id"].unique())
        self._row_of_movie = {int(m): row for row, m in enumerate(self.movie_ids)}
        film_rows = ratings["movie_id"].map(self._row_of_movie).to_numpy()
        user_codes, user_ids = pd.factorize(ratings["user_id"], sort=True)
        shape = (len(self.movie_ids), len(user_ids))

        # Films x users. Z holds residuals; B marks which ratings exist (1 = rated). Keeping
        # B separate is what lets a missing rating differ from a residual that is exactly 0.
        z = sparse.csr_matrix((residuals, (film_rows, user_codes)), shape=shape)
        b = sparse.csr_matrix((np.ones(len(ratings)), (film_rows, user_codes)), shape=shape)

        numerator = (z @ z.T).toarray()
        # squares[i, j] = Σ over users who rated BOTH i and j of z_ui².
        squares = (z.multiply(z) @ b.T).toarray()
        self.support = np.rint((b @ b.T).toarray()).astype(int)
        denominator = np.sqrt(squares * squares.T)
        cosine = np.divide(
            numerator,
            denominator,
            out=np.zeros_like(numerator),
            where=denominator > MIN_DENOMINATOR,
        )
        cosine[self.support < self.min_support] = 0.0
        if self.shrinkage > 0:
            cosine *= self.support / (self.support + self.shrinkage)
        np.fill_diagonal(cosine, 0.0)  # a film is not its own neighbor
        self.similarity = cosine

        # Per user: which films they rated and how far each rating was from the baseline.
        user_of_row = np.asarray(user_ids)[user_codes]
        order = np.argsort(user_of_row, kind="stable")
        boundaries = np.flatnonzero(np.diff(user_of_row[order])) + 1
        for chunk in np.split(order, boundaries):
            user_id = int(user_of_row[chunk[0]])
            self._user_rows[user_id] = film_rows[chunk]
            self._user_residuals[user_id] = residuals[chunk]

    def neighbor_term(self, user_id: int, film_rows: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Σ sim·z / Σ|sim| over the user's top-k neighbors, for each film row given.

        Returns (term, has_neighbor). term is 0 where the user rated no eligible neighbor.
        """
        rated = self._user_rows.get(user_id)
        if rated is None or len(film_rows) == 0:
            return np.zeros(len(film_rows)), np.zeros(len(film_rows), dtype=bool)
        sims = self.similarity[np.ix_(film_rows, rated)]  # candidates x films the user rated
        if not self.use_negative:
            sims = np.where(sims > 0, sims, 0.0)
        if rated.size > self.k_neighbors:
            # Keep the k largest |sim| per candidate. Stable sort: ties keep the order of the
            # user's ratings, so results are repeatable.
            order = np.argsort(-np.abs(sims), axis=1, kind="stable")
            keep = np.zeros_like(sims, dtype=bool)
            np.put_along_axis(keep, order[:, : self.k_neighbors], True, axis=1)
            sims = np.where(keep, sims, 0.0)
        denominator = np.abs(sims).sum(axis=1)
        has_neighbor = denominator > MIN_DENOMINATOR
        numerator = sims @ self._user_residuals[user_id]
        term = np.divide(numerator, denominator, out=np.zeros_like(numerator), where=has_neighbor)
        return term, has_neighbor

    def predict(self, user_ids: pd.Series, movie_ids: pd.Series) -> np.ndarray:
        """r̂_ui for each pair (not clipped). Unknown user or film: the bias baseline."""
        predictions = self.baseline.predict(user_ids, movie_ids)
        pairs = pd.DataFrame(
            {"user_id": user_ids.to_numpy(), "row": movie_ids.map(self._row_of_movie).to_numpy()}
        )
        with_neighbors = 0
        known = pairs[pairs["row"].notna()]
        for user_id, group in known.groupby("user_id"):
            term, has_neighbor = self.neighbor_term(int(user_id), group["row"].to_numpy(int))
            predictions[group.index.to_numpy()] += term
            with_neighbors += int(has_neighbor.sum())
        self.fallback_share = 1 - with_neighbors / len(pairs) if len(pairs) else 0.0
        return predictions

    def recommend(self, user_id: int, k: int) -> list[ScoredItem]:
        rated = set(self._user_rows.get(user_id, np.array([], dtype=int)).tolist())
        rows = np.array([r for r in range(len(self.movie_ids)) if r not in rated], dtype=int)
        movie_ids = self.movie_ids[rows]
        scores = self.baseline.predict(pd.Series([user_id] * len(rows)), pd.Series(movie_ids))
        term, has_neighbor = self.neighbor_term(user_id, rows)
        scores = scores + term
        self._scored += len(rows)
        self._with_neighbor += int(has_neighbor.sum())
        # Highest score first; ties broken by lower movie_id (independent of the target).
        order = np.lexsort((movie_ids, -scores))[:k]
        return [ScoredItem(movie_id=int(movie_ids[i]), score=float(scores[i])) for i in order]

    def recommend_fallback_share(self) -> float:
        """Share of (user, candidate film) scores in `recommend` calls that had no neighbor."""
        return 1 - self._with_neighbor / self._scored if self._scored else 0.0
