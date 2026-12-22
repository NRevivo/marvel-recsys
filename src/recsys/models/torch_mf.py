"""Matrix factorization in PyTorch with two objectives: explicit MSE and pairwise BPR.

The same embedding model, two different questions:

MSE ("how much will u like i?"). The NumPy model's objective exactly (models/mf.py):
    r̂_ui = μ + b_u + b_i + p_u·q_i
    J = mean over ratings of ½ e² + ½ λ_f (‖p_u‖² + ‖q_i‖²) + ½ λ_b (b_u² + b_i²)
PyTorch computes the gradients with autograd (`loss.backward()`); tests/test_torch_mf.py
checks they equal the hand-derived NumPy gradients. Adam replaces plain SGD.

BPR ("which film will u pick next?", Rendle et al. 2009). Implicit feedback: a rated film is
a positive, whatever the rating (or only ratings >= `positive_rating`). For a positive (u, i)
and a sampled negative j the user did not rate, the score x_ui = b_i + p_u·q_i should be higher:
    loss = −log σ(x_ui − x_uj) + ½ λ_f (‖p_u‖² + ‖q_i‖² + ‖q_j‖²) + ½ λ_b (b_i² + b_j²)
−log σ(d) is a smooth version of "count 1 when the pair is in the wrong order", so BPR
maximizes a smoothed AUC per user: exactly the "which" signal the explicit models missed
(their taste terms had AUC ≈ 0.5 for watched vs not watched). There is no user bias and no μ:
they add the same amount to x_ui and x_uj and cancel in the difference.

Temporally valid negatives. A positive (u, i) has a time t (when u rated i). A negative must
be a film u could have picked instead AT THAT TIME: released at or before t, and never rated
by u in the history. A film released after t is not a "rejected" film, so using it as a
negative would teach the model that users avoid films that did not exist yet (and push new
releases down). Sampling: films sorted by release date; for each positive, n(t) = number of
films released by t; draw uniformly among those n(t); redraw the ones the user rated.

Convergence: as in the NumPy model: after min_epochs, a plateau (best objective not improved by
more than `tolerance` for `patience` epochs) halves Adam's learning rate, up to `max_decays`
times, then training stops. A constant step stops in a noise ball (measured: Adam at lr 0.01
stopped with the MSE objective 9% above the ALS optimum). For BPR the monitored objective is
the loss on a FIXED set of triples drawn once with the seed, so it does not jump with each
epoch's fresh negatives.

Cold start and ranking: as the NumPy model. Unseen users/films have zero parameters (an
unseen user is ranked by b_i); only films with a training rating are ranked; ties by id.
"""

import numpy as np
import pandas as pd
import torch

from recsys.models.base import ScoredItem

LOSSES = ("mse", "bpr")


class TorchMF:
    def __init__(
        self,
        loss: str = "mse",
        n_factors: int = 8,
        factor_reg: float = 0.1,
        bias_reg: float = 0.02,
        learning_rate: float = 0.01,
        batch_size: int = 1024,
        max_epochs: int = 200,
        min_epochs: int = 10,
        patience: int = 5,
        tolerance: float = 1e-4,
        init_std: float = 0.1,
        seed: int = 42,
        positive_rating: float | None = None,
        release_dates: pd.Series | None = None,
        monitor_size: int = 100_000,
        lr_decay: float = 0.5,
        max_decays: int = 3,
    ) -> None:
        if loss not in LOSSES:
            raise ValueError(f"loss must be one of {LOSSES}, got {loss!r}")
        if n_factors < 1 or batch_size < 1 or min_epochs < 1 or patience < 1:
            raise ValueError("n_factors, batch_size, min_epochs and patience must be >= 1")
        if min_epochs > max_epochs or learning_rate <= 0 or factor_reg < 0 or bias_reg < 0:
            raise ValueError("need min_epochs <= max_epochs, learning_rate > 0, reg >= 0")
        self.loss = loss
        self.n_factors = n_factors
        self.factor_reg = factor_reg
        self.bias_reg = bias_reg
        self.learning_rate = learning_rate
        self.batch_size = batch_size
        self.max_epochs = max_epochs
        self.min_epochs = min_epochs
        self.patience = patience
        self.tolerance = tolerance
        self.init_std = init_std
        self.seed = seed
        self.positive_rating = positive_rating
        self.release_dates = release_dates  # movie_id -> Timestamp; None: every film always out
        self.monitor_size = monitor_size
        self.lr_decay = lr_decay
        self.max_decays = max_decays

        self.global_mean = 0.0
        self.user_ids = pd.Index([], dtype=int)
        self.movie_ids = pd.Index([], dtype=int)
        self.user_factors = np.zeros((0, n_factors))
        self.item_factors = np.zeros((0, n_factors))
        self.user_bias = np.zeros(0)
        self.item_bias = np.zeros(0)
        self.history: list[dict] = []
        self.converged = False
        self.num_triples_dropped = 0
        self._seen_rows_by_user: dict[int, np.ndarray] = {}

    # ----------------------------------------------------------------------------- training
    def fit(self, ratings: pd.DataFrame) -> None:
        torch.manual_seed(self.seed)
        rng = np.random.default_rng(self.seed)
        self.global_mean = float(ratings["rating"].mean())
        self.user_ids = pd.Index(np.sort(ratings["user_id"].unique()))
        self.movie_ids = pd.Index(np.sort(ratings["movie_id"].unique()))
        users = self.user_ids.get_indexer(ratings["user_id"])
        items = self.movie_ids.get_indexer(ratings["movie_id"])
        n_users, n_items, k = len(self.user_ids), len(self.movie_ids), self.n_factors

        params = {
            "user_factors": torch.randn(n_users, k, dtype=torch.float64) * self.init_std,
            "item_factors": torch.randn(n_items, k, dtype=torch.float64) * self.init_std,
            "user_bias": torch.zeros(n_users, dtype=torch.float64),
            "item_bias": torch.zeros(n_items, dtype=torch.float64),
        }
        for tensor in params.values():
            tensor.requires_grad_(True)
        optimizer = torch.optim.Adam(params.values(), lr=self.learning_rate)

        if self.loss == "mse":
            data = (users, items, ratings["rating"].to_numpy(dtype=float))
            monitor = data
        else:
            data = self._bpr_positives(ratings, users, items)
            monitor = self._bpr_triples(*_take(data, rng, self.monitor_size), rng)

        self.history, self.converged = [], False
        best, epochs_without_progress, decays = np.inf, 0, 0
        for epoch in range(1, self.max_epochs + 1):
            epoch_data = data if self.loss == "mse" else self._bpr_triples(*data, rng)
            order = rng.permutation(len(epoch_data[0]))
            for start in range(0, len(order), self.batch_size):
                batch = [
                    torch.as_tensor(a[order[start : start + self.batch_size]]) for a in epoch_data
                ]
                optimizer.zero_grad()
                self._batch_loss(params, *batch).backward()
                optimizer.step()
            with torch.no_grad():
                current = float(self._batch_loss(params, *[torch.tensor(a) for a in monitor]))
            if not np.isfinite(current):
                raise FloatingPointError(f"Training diverged at epoch {epoch}")
            learning_rate = optimizer.param_groups[0]["lr"]
            self.history.append(
                {"epoch": epoch, "objective": current, "learning_rate": learning_rate}
            )
            if current < best * (1 - self.tolerance):  # both losses are > 0
                best, epochs_without_progress = current, 0
            else:
                epochs_without_progress += 1
            if epoch >= self.min_epochs and epochs_without_progress >= self.patience:
                if decays >= self.max_decays:
                    self.converged = True
                    break
                optimizer.param_groups[0]["lr"] = learning_rate * self.lr_decay
                decays, epochs_without_progress = decays + 1, 0

        self.user_factors = params["user_factors"].detach().numpy().copy()
        self.item_factors = params["item_factors"].detach().numpy().copy()
        self.user_bias = params["user_bias"].detach().numpy().copy()
        self.item_bias = params["item_bias"].detach().numpy().copy()
        if self.loss == "bpr":  # no user bias and no μ in BPR scores
            self.user_bias[:] = 0.0
        seen = pd.DataFrame({"user": users, "item": items}).groupby("user")["item"]
        self._seen_rows_by_user = {self.user_ids[row]: rows.to_numpy() for row, rows in seen}

    def _batch_loss(self, params: dict, *batch: torch.Tensor) -> torch.Tensor:
        if self.loss == "mse":
            return mse_objective(params, *batch, self.global_mean, self.factor_reg, self.bias_reg)
        return bpr_objective(params, *batch, self.factor_reg, self.bias_reg)

    def _bpr_positives(self, ratings: pd.DataFrame, users: np.ndarray, items: np.ndarray):
        """Positive (user, film) pairs, their rating times, and the negative-sampling tables."""
        keep = np.ones(len(ratings), dtype=bool)
        if self.positive_rating is not None:
            keep = ratings["rating"].to_numpy() >= self.positive_rating
        n_items = len(self.movie_ids)
        # Every rated pair (also the ones that are not positives): never a negative.
        self._rated_keys = np.unique(users.astype(np.int64) * n_items + items)
        if self.release_dates is None:
            released = np.full(n_items, np.iinfo(np.int64).min)
        else:
            dates = pd.to_datetime(self.release_dates.reindex(self.movie_ids))
            if dates.isna().any():
                raise ValueError("release_dates is missing films that have ratings")
            released = dates.to_numpy().astype("datetime64[s]").astype(np.int64)
        self._films_by_release = np.argsort(released, kind="stable")
        self._release_sorted = released[self._films_by_release]
        times = ratings["timestamp"].to_numpy(dtype=np.int64)
        return users[keep], items[keep], times[keep]

    def _bpr_triples(self, users, items, times, rng: np.random.Generator):
        """One temporally valid negative per positive; drops positives with no valid negative."""
        n_items = len(self.movie_ids)
        available = np.searchsorted(self._release_sorted, times, side="right")  # films out by t
        negatives = np.empty(len(users), dtype=np.int64)
        todo = np.arange(len(users))
        for _ in range(100):
            if len(todo) == 0:
                break
            draws = (rng.random(len(todo)) * available[todo]).astype(np.int64)
            negatives[todo] = self._films_by_release[draws]
            rated = np.isin(
                users[todo].astype(np.int64) * n_items + negatives[todo], self._rated_keys
            )
            todo = todo[rated]
        keep = np.ones(len(users), dtype=bool)
        keep[todo] = False  # the user rated every film released by t
        self.num_triples_dropped = int(len(todo))
        if not keep.any():
            raise ValueError("No BPR triple: every user rated every film released by then")
        return users[keep], items[keep], negatives[keep]

    # ---------------------------------------------------------------------------- inference
    def predict(self, user_ids: pd.Series, movie_ids: pd.Series) -> np.ndarray:
        """Rating prediction (MSE model only); unseen user or film -> zero parameters."""
        if self.loss != "mse":
            raise ValueError("A BPR model scores order, not ratings: no rating prediction")
        users = self.user_ids.get_indexer(user_ids)
        items = self.movie_ids.get_indexer(movie_ids)
        known_user, known_item = users >= 0, items >= 0
        prediction = np.full(len(users), self.global_mean)
        prediction[known_user] += self.user_bias[users[known_user]]
        prediction[known_item] += self.item_bias[items[known_item]]
        both = known_user & known_item
        prediction[both] += np.einsum(
            "ij,ij->i", self.user_factors[users[both]], self.item_factors[items[both]]
        )
        return prediction

    def scores(self, user_id: int) -> np.ndarray:
        """Score of every training film for one user (b_i + p_u·q_i, + b_u for MSE)."""
        scores = self.item_bias.copy()
        row = self.user_ids.get_indexer([user_id])[0]
        if row >= 0:
            scores += self.user_bias[row] + self.item_factors @ self.user_factors[row]
        return scores

    def recommend(self, user_id: int, k: int) -> list[ScoredItem]:
        scores = self.scores(user_id)
        seen = self._seen_rows_by_user.get(user_id, np.array([], dtype=int))
        candidates = np.setdiff1d(np.arange(len(self.movie_ids)), seen)
        movie_ids = self.movie_ids.to_numpy()[candidates]
        order = np.lexsort((movie_ids, -scores[candidates]))[:k]
        return [
            ScoredItem(movie_id=int(movie_ids[i]), score=float(scores[candidates][i]))
            for i in order
        ]


def mse_objective(params, users, items, values, global_mean, factor_reg, bias_reg):
    """Mean of ½ e² + ½ λ_f (‖p‖² + ‖q‖²) + ½ λ_b (b_u² + b_i²) over the given ratings."""
    p, q = params["user_factors"][users], params["item_factors"][items]
    b_u, b_i = params["user_bias"][users], params["item_bias"][items]
    error = values - (global_mean + b_u + b_i + (p * q).sum(dim=1))
    penalty = factor_reg * ((p**2).sum(dim=1) + (q**2).sum(dim=1)) + bias_reg * (b_u**2 + b_i**2)
    return 0.5 * (error**2 + penalty).mean()


def bpr_objective(params, users, positives, negatives, factor_reg, bias_reg):
    """Mean of −log σ(x_ui − x_uj) + ½ λ_f (‖p_u‖²+‖q_i‖²+‖q_j‖²) + ½ λ_b (b_i²+b_j²)."""
    p = params["user_factors"][users]
    q_i, q_j = params["item_factors"][positives], params["item_factors"][negatives]
    b_i, b_j = params["item_bias"][positives], params["item_bias"][negatives]
    difference = (b_i + (p * q_i).sum(dim=1)) - (b_j + (p * q_j).sum(dim=1))
    penalty = factor_reg * ((p**2).sum(dim=1) + (q_i**2).sum(dim=1) + (q_j**2).sum(dim=1))
    penalty = penalty + bias_reg * (b_i**2 + b_j**2)
    # softplus(−d) = −log σ(d), computed without overflow
    return (torch.nn.functional.softplus(-difference) + 0.5 * penalty).mean()


def _take(arrays: tuple, rng: np.random.Generator, size: int) -> tuple:
    """A fixed random subset of the positives (for the monitored objective)."""
    rows = rng.choice(len(arrays[0]), size=min(size, len(arrays[0])), replace=False)
    return tuple(a[rows] for a in arrays)
