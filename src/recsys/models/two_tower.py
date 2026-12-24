"""Two-tower model: one network turns a user's history into a vector, another turns a film into
a vector, and the score is their dot product (plus how good and how new the film is).

    score(u, j) = f_U(H_u) · f_I(j) + b_j + a[age of j]

User tower. H_u is the set of films u rated, each marked liked (rating >= 4) or not. Every
(film, liked or not) pair has a learned vector; the user is their mean, optionally passed
through a small MLP. There is no parameter per user, so a new user who picks three films gets a
vector at once, with no training (`scores_from_history`).

Item tower. A learned vector e_j per film plus the film's content features x_j:
    linear:  f_I(j) = e_j + W x_j          MLP:  f_I(j) = MLP([x_j ; e_j])
A film nobody rated has no trained e_j or b_j. ID dropout prepares the model for it: in every
batch each film loses e_j and b_j with probability `id_dropout`, so the features (and the age
term) must also work alone. At inference an unrated film uses exactly that path.

Age term. a[...] is one learned number per age group (days since release when the rating was
given). Stage 6 showed that most of the cold-start gain is "new films get watched"; this lets
the network learn that from past releases instead of getting it from a separate rule.

Training. Each liked rating (u, i, t) is one question: "which film did u like?", answered with
softmax cross-entropy over the films u could have picked:
    L = −log( exp s(u,i) / Σ_{k in C} exp s(u,k) )
- C = films released by time t that u never rated, plus i itself. A film that did not exist yet
  is not a rejected film (same rule as the BPR negatives in torch_mf.py).
- i is removed from H_u. Otherwise the model sees the answer in its input.
- `history="others"` uses all other films u rated, `history="past"` only those rated before t.

Early stopping. A share of USERS is held out of the updates. As users have no parameters, the
loss on held-out users is an honest estimate for new users. On a plateau the learning rate is
halved, then training stops and the best epoch's weights are restored. Held-out users still get
recommendations: the tower only needs their history.
"""

import copy
from collections.abc import Iterable

import numpy as np
import pandas as pd
import torch
from torch import nn

from recsys.models.base import ScoredItem

HISTORY_MODES = ("others", "past")
SECONDS_PER_DAY = 86_400


class TwoTowerNetwork(nn.Module):
    """The two towers. Works on batches of users against all films at once."""

    def __init__(
        self,
        features: torch.Tensor | None,
        n_films: int,
        dim: int,
        hidden: int,
        dropout: float,
        n_ages: int,
        init_std: float,
    ) -> None:
        super().__init__()
        self.features = features
        # Two history vectors per film: rows 0..n-1 "liked it", rows n..2n-1 "rated it below 4".
        self.history_vectors = nn.Parameter(torch.randn(2 * n_films, dim) * init_std)
        self.film_vectors = nn.Parameter(torch.randn(n_films, dim) * init_std)
        self.film_bias = nn.Parameter(torch.zeros(n_films))
        self.age_bias = nn.Parameter(torch.zeros(n_ages)) if n_ages else None
        n_features = 0 if features is None else features.shape[1]
        self.user_mlp = self.film_mlp = self.feature_map = None
        if hidden:
            self.user_mlp = _mlp(dim, hidden, dim, dropout)
            self.film_mlp = _mlp(n_features + dim, hidden, dim, dropout)
        elif features is not None:
            self.feature_map = nn.Linear(n_features, dim, bias=False)

    def user_tower(self, history: torch.Tensor) -> torch.Tensor:
        """`history`: users x 2n table of 0/1. An empty history gives the zero mean."""
        counts = history.sum(dim=1, keepdim=True).clamp(min=1)
        mean = (history / counts) @ self.history_vectors
        return mean if self.user_mlp is None else self.user_mlp(mean)

    def film_tower(self, has_id: torch.Tensor) -> torch.Tensor:
        """`has_id`: 1 to use the film's own vector, 0 for the features-only path."""
        vectors = self.film_vectors * has_id[:, None]
        if self.film_mlp is not None:
            parts = [vectors] if self.features is None else [self.features, vectors]
            return self.film_mlp(torch.cat(parts, dim=1))
        return vectors if self.feature_map is None else vectors + self.feature_map(self.features)

    def forward(
        self, history: torch.Tensor, ages: torch.Tensor | None, has_id: torch.Tensor
    ) -> torch.Tensor:
        """Scores, users x films. `ages`: age group of every film (users x films, or films)."""
        scores = self.user_tower(history) @ self.film_tower(has_id).T + self.film_bias * has_id
        return scores if self.age_bias is None else scores + self.age_bias[ages]


def _mlp(size_in: int, hidden: int, size_out: int, dropout: float) -> nn.Sequential:
    return nn.Sequential(
        nn.Linear(size_in, hidden), nn.ReLU(), nn.Dropout(dropout), nn.Linear(hidden, size_out)
    )


class TwoTowerRecommender:
    def __init__(
        self,
        release_dates: pd.Series,
        film_features: pd.DataFrame | None = None,
        dim: int = 32,
        hidden: int = 0,
        dropout: float = 0.0,
        id_dropout: float = 0.0,
        age_edges_days: Iterable[int] = (),
        history: str = "others",
        relevant_rating: float = 4.0,
        learning_rate: float = 0.003,
        weight_decay: float = 0.0,
        batch_size: int = 1024,
        max_epochs: int = 100,
        patience: int = 3,
        max_decays: int = 2,
        tolerance: float = 1e-4,
        held_out_users: float = 0.05,
        init_std: float = 0.05,
        seed: int = 42,
    ) -> None:
        """`release_dates` and `film_features` are indexed by movie_id. Without features only
        films with a training rating can be ranked."""
        if history not in HISTORY_MODES:
            raise ValueError(f"history must be one of {HISTORY_MODES}, got {history!r}")
        if not 0 < held_out_users < 1 or not 0 <= id_dropout < 1 or not 0 <= dropout < 1:
            raise ValueError("need 0 < held_out_users < 1 and dropout rates in [0, 1)")
        if id_dropout and film_features is None:
            raise ValueError("id_dropout needs film features to fall back on")
        self.release_dates = release_dates
        self.film_features = film_features
        self.dim, self.hidden, self.dropout, self.id_dropout = dim, hidden, dropout, id_dropout
        self.age_edges = np.array(sorted(age_edges_days)) * SECONDS_PER_DAY
        self.history_mode = history
        self.relevant_rating = relevant_rating
        self.learning_rate, self.weight_decay = learning_rate, weight_decay
        self.batch_size, self.max_epochs, self.patience = batch_size, max_epochs, patience
        self.max_decays, self.tolerance = max_decays, tolerance
        self.held_out_users, self.init_std, self.seed = held_out_users, init_std, seed

        self.movie_ids = np.sort(release_dates.index.to_numpy())
        self.row_of_movie = {int(m): row for row, m in enumerate(self.movie_ids)}
        self.released = (
            pd.to_datetime(release_dates.loc[self.movie_ids])
            .to_numpy()
            .astype("datetime64[s]")
            .astype(np.int64)
        )
        self.history: list[dict] = []
        self.converged = False
        self.best_epoch = 0

    # ----------------------------------------------------------------------------- training
    def fit(self, ratings: pd.DataFrame) -> None:
        torch.manual_seed(self.seed)
        rng = np.random.default_rng(self.seed)
        self._load_history(ratings)
        liked = ratings["rating"].to_numpy() >= self.relevant_rating
        users = self.user_ids.get_indexer(ratings["user_id"])[liked]
        films = np.searchsorted(self.movie_ids, ratings["movie_id"].to_numpy())[liked]
        times = ratings["timestamp"].to_numpy(dtype=np.int64)[liked]

        n_held_out = max(1, round(self.held_out_users * len(self.user_ids)))
        held_out = np.zeros(len(self.user_ids), dtype=bool)
        held_out[rng.choice(len(self.user_ids), n_held_out, replace=False)] = True
        train = np.flatnonzero(~held_out[users])
        monitor = np.flatnonzero(held_out[users])
        if len(train) == 0 or len(monitor) == 0:
            raise ValueError("Both the training and the held-out users need liked films")

        self.network = self._make_network()
        optimizer = torch.optim.AdamW(
            self.network.parameters(), lr=self.learning_rate, weight_decay=self.weight_decay
        )
        self.history, self.converged, self.best_epoch = [], False, 0
        best, best_weights, stale, decays = np.inf, None, 0, 0
        for epoch in range(1, self.max_epochs + 1):
            self.network.train()
            total = 0.0
            for rows in np.array_split(
                rng.permutation(train), max(1, round(len(train) / self.batch_size))
            ):
                keep_id = torch.rand(len(self.movie_ids)) >= self.id_dropout
                has_id = self.has_ratings * keep_id
                optimizer.zero_grad()
                loss = self._loss(users[rows], films[rows], times[rows], has_id)
                loss.backward()
                optimizer.step()
                total += float(loss.detach()) * len(rows)
            current = self._monitor_loss(users[monitor], films[monitor], times[monitor])
            if not np.isfinite(current):
                raise FloatingPointError(f"Training diverged at epoch {epoch}")
            rate = optimizer.param_groups[0]["lr"]
            self.history.append(
                {
                    "epoch": epoch,
                    "objective": total / len(train),
                    "held_out_loss": current,
                    "learning_rate": rate,
                }
            )
            if current < best * (1 - self.tolerance):
                best, stale, self.best_epoch = current, 0, epoch
                best_weights = copy.deepcopy(self.network.state_dict())
            else:
                stale += 1
            if stale >= self.patience:
                if decays == self.max_decays:
                    self.converged = True
                    break
                optimizer.param_groups[0]["lr"] = rate / 2
                decays, stale = decays + 1, 0
        self.network.load_state_dict(best_weights)
        self.network.eval()

    def _load_history(self, ratings: pd.DataFrame) -> None:
        """Dense users x films tables: with 72 films they are small and fast to index."""
        self.user_ids = pd.Index(np.sort(ratings["user_id"].unique()))
        users = self.user_ids.get_indexer(ratings["user_id"])
        films = np.searchsorted(self.movie_ids, ratings["movie_id"].to_numpy())
        n_users, n_films = len(self.user_ids), len(self.movie_ids)
        liked = ratings["rating"].to_numpy() >= self.relevant_rating
        self._tokens = np.zeros((n_users, 2 * n_films), dtype=np.float32)
        self._tokens[users, films + n_films * ~liked] = 1.0
        self._rated_at = np.full((n_users, n_films), np.iinfo(np.int64).max)  # max: not rated
        self._rated_at[users, films] = ratings["timestamp"].to_numpy(dtype=np.int64)
        self._now = int(ratings["timestamp"].max())  # the list is made right after the last rating
        self.has_ratings = torch.zeros(n_films)
        self.has_ratings[np.unique(films)] = 1.0

    def _make_network(self) -> TwoTowerNetwork:
        features = None
        if self.film_features is not None:
            table = self.film_features.loc[self.movie_ids].to_numpy(dtype=np.float32)
            features = torch.from_numpy(table[:, (table != 0).any(axis=0)])
        n_ages = len(self.age_edges) + 1 if len(self.age_edges) else 0
        return TwoTowerNetwork(
            features,
            len(self.movie_ids),
            self.dim,
            self.hidden,
            self.dropout,
            n_ages,
            self.init_std,
        )

    def _batch(self, users: np.ndarray, films: np.ndarray, times: np.ndarray):
        """History without the target film, age groups, and which films compete with it."""
        n_films = len(self.movie_ids)
        rows = np.arange(len(users))
        history = self._tokens[users].copy()
        history[rows, films] = 0.0  # the target is a liked film, so only its "liked" cell is set
        if self.history_mode == "past":
            earlier = self._rated_at[users] < times[:, None]
            history *= np.concatenate([earlier, earlier], axis=1)
        never_rated = self._rated_at[users] == np.iinfo(np.int64).max
        competes = never_rated & (self.released[None, :] <= times[:, None])
        competes[rows, films] = True
        assert history.shape[1] == 2 * n_films
        return history, self._ages(times[:, None]), competes

    def _ages(self, times: np.ndarray) -> np.ndarray:
        """Age group of every film at the given times; a film not out yet counts as new."""
        return np.searchsorted(self.age_edges, times - self.released, side="right")

    def _loss(self, users, films, times, has_id: torch.Tensor) -> torch.Tensor:
        history, ages, competes = self._batch(users, films, times)
        scores = self.network(torch.from_numpy(history), torch.from_numpy(ages), has_id)
        scores = scores.masked_fill(~torch.from_numpy(competes), -torch.inf)
        return nn.functional.cross_entropy(scores, torch.from_numpy(films))

    @torch.no_grad()
    def _monitor_loss(self, users, films, times) -> float:
        self.network.eval()
        total = 0.0
        for start in range(0, len(users), 8192):
            part = slice(start, start + 8192)
            loss = self._loss(users[part], films[part], times[part], self.has_ratings)
            total += float(loss) * len(users[part])
        return total / len(users)

    # ---------------------------------------------------------------------------- inference
    def scores(self, user_id: int) -> np.ndarray:
        """Score of every film (order of `movie_ids`). An unknown user has an empty history."""
        row = self.user_ids.get_indexer([user_id])[0]
        tokens = self._tokens[row] if row >= 0 else np.zeros(2 * len(self.movie_ids), np.float32)
        return sum(self._parts(tokens).values())

    def scores_from_history(self, liked: Iterable[int], other: Iterable[int] = ()) -> np.ndarray:
        """Scores for someone who is not in the training data, from film ids they liked (e.g.
        onboarding picks) and films they saw and did not like."""
        tokens = np.zeros(2 * len(self.movie_ids), dtype=np.float32)
        tokens[[self.row_of_movie[m] for m in liked]] = 1.0
        tokens[[self.row_of_movie[m] + len(self.movie_ids) for m in other]] = 1.0
        return sum(self._parts(tokens).values())

    def contributions(self, user_id: int) -> pd.DataFrame:
        """Films x (taste, film, age): parts that add up to the score."""
        row = self.user_ids.get_indexer([user_id])[0]
        tokens = self._tokens[row] if row >= 0 else np.zeros(2 * len(self.movie_ids), np.float32)
        return pd.DataFrame(self._parts(tokens), index=pd.Index(self.movie_ids, name="movie_id"))

    @torch.no_grad()
    def _parts(self, tokens: np.ndarray) -> dict[str, np.ndarray]:
        network = self.network
        user = network.user_tower(torch.from_numpy(tokens[None, :]))
        parts = {
            "taste": (network.film_tower(self.has_ratings) @ user[0]).numpy(),
            "film": (network.film_bias * self.has_ratings).numpy(),
        }
        if network.age_bias is not None:
            parts["age"] = network.age_bias.numpy()[self._ages(np.array([self._now]))]
        return parts

    def recommend(self, user_id: int, k: int) -> list[ScoredItem]:
        scores = self.scores(user_id)
        row = self.user_ids.get_indexer([user_id])[0]
        allowed = np.ones(len(self.movie_ids), dtype=bool)
        if row >= 0:
            allowed = self._rated_at[row] == np.iinfo(np.int64).max
        if self.film_features is None:
            allowed = allowed & (self.has_ratings.numpy() > 0)
        candidates = np.flatnonzero(allowed)
        order = np.lexsort((self.movie_ids[candidates], -scores[candidates]))[:k]
        return [
            ScoredItem(int(self.movie_ids[candidates[i]]), float(scores[candidates[i]]))
            for i in order
        ]
