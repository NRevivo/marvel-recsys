"""Matrix factorization (biased MF, "Funk SVD"), trained with mini-batch SGD or with ALS.

Model. Every user u gets a vector p_u and every film i a vector q_i, both of length k
(the number of latent factors), on top of the bias baseline:

    r̂_ui = μ + b_u + b_i + p_u · q_i

The biases explain "generous user" and "well-liked film"; the dot product explains taste:
if p_u and q_i point the same way, u likes i more than the biases predict. Nobody tells the
model what a factor means; with enough data one may end up as "cosmic and funny" (Guardians,
Ragnarok) versus "grounded and dark" (Logan, Winter Soldier).

Objective. Mean over the N training ratings of a per-rating loss with L2 penalties:

    J = (1/N) Σ_(u,i) ℓ_ui
    ℓ_ui = ½ e_ui²  +  ½ λ_f (‖p_u‖² + ‖q_i‖²)  +  ½ λ_b (b_u² + b_i²),   e_ui = r_ui − r̂_ui

The penalty sits inside the per-rating loss (as in Funk's and Koren's SGD), so a user or film
with many ratings is penalized more often but also pulled by more data. μ is the training
mean and is not learned. The ½ makes the gradients clean:

    ∂ℓ/∂b_u = −e + λ_b b_u          ∂ℓ/∂b_i = −e + λ_b b_i
    ∂ℓ/∂p_u = −e q_i + λ_f p_u      ∂ℓ/∂q_i = −e p_u + λ_f q_i

Training. Each epoch shuffles the ratings and walks through them in mini-batches. For each
batch, every parameter moves by −learning_rate × the SUM of its per-rating gradients in the
batch (np.add.at accumulates repeats: a film rated 20 times in a batch gets 20 terms). With
batch_size 1 this is exactly classic SGD; larger batches evaluate all gradients at the
parameters from the start of the batch, which is close to SGD for small batches and much
faster in NumPy. A mean instead of a sum would divide each film's step by the batch size and
make users with 5 ratings barely move. J is non-convex in (p, q), so the result depends on
the starting point: the seed fixes both the initial vectors and the shuffling order.

Convergence. After every epoch J, the training RMSE and the norm of the full gradient ∇J are
computed on all training ratings and stored in `history`. A per-epoch "J barely moved" rule is
not enough: starting from small random vectors, SGD sits near the saddle point p = q = 0 where
J falls slowly for many epochs before the factors grow (measured 2026-12-21: such a rule
stopped at epoch 31 while J still had 18% to fall). So training stops only when
- at least `min_epochs` epochs have run, and
- the best J so far has not improved by more than `tolerance` (relative) for `patience`
  epochs in a row, `max_decays` times.
Each time patience runs out before the last, the learning rate is halved (`lr_decay`) and the
count restarts ("reduce on plateau"). Why: with a constant step SGD does not settle on a
stationary point but in a noise ball around it, whose size grows with the step (measured: at
lr 0.05 the gradient norm stayed near 1e-2 and J sat 4% above the ALS value). Smaller steps
shrink the ball. After `max_epochs` training stops anyway and `converged` is False. A
non-finite J raises (learning rate too high). The final gradient norm says how close to a
stationary point SGD got. A falling training J does not
prove the model generalizes: λ limits overfitting and is chosen on validation.

ALS (solver="als"). The same J is minimized by alternating exact block updates: with all
film parameters fixed, J splits into one independent ridge regression per user in
(p_u, b_u), with features z_i = [q_i, 1], target r_ui − μ − b_i and penalty n_u·diag(λ_f, λ_b)
(n_u = the user's rating count, because the penalty is inside every rating's loss):

    (Σ_i z_i z_iᵀ + n_u Λ) [p_u; b_u] = Σ_i (r_ui − μ − b_i) z_i

then the same for films. Each block update is the exact minimum of J in that block, so J never
goes up (a "sweep" plays the role of an epoch). This proves monotone descent to a stationary
point, NOT a global minimum: J is non-convex in (p, q), and different starting points can end
at different values. ALS needs λ_f > 0 and λ_b > 0 (the systems must be invertible).

Cold start. A user or film with no training rating has no learned parameters: its biases
and vector are 0. A new film is predicted at μ + b_u, a new user at μ + b_i (the bias
baseline's fallback). Rankings cover only films with a training rating, for the same reason
as the bias baseline: every new film would tie at μ + b_u.
"""

import numpy as np
import pandas as pd
from scipy import sparse

from recsys.models.base import ScoredItem


class MatrixFactorization:
    def __init__(
        self,
        n_factors: int = 32,
        learning_rate: float = 0.01,
        factor_reg: float = 0.05,
        bias_reg: float = 0.02,
        batch_size: int = 256,
        max_epochs: int = 400,
        tolerance: float = 1e-4,
        init_std: float = 0.1,
        seed: int = 42,
        min_epochs: int = 20,
        patience: int = 10,
        solver: str = "sgd",
        lr_decay: float = 0.5,
        max_decays: int = 3,
    ) -> None:
        if n_factors < 0 or batch_size < 1 or max_epochs < 1:
            raise ValueError("n_factors must be >= 0, batch_size and max_epochs >= 1")
        if learning_rate <= 0 or factor_reg < 0 or bias_reg < 0 or init_std < 0:
            raise ValueError("learning_rate must be > 0; regularization and init_std >= 0")
        if min_epochs < 1 or patience < 1 or min_epochs > max_epochs:
            raise ValueError("need 1 <= min_epochs <= max_epochs and patience >= 1")
        if not 0 < lr_decay <= 1 or max_decays < 0:
            raise ValueError("need 0 < lr_decay <= 1 and max_decays >= 0")
        if solver not in ("sgd", "als"):
            raise ValueError(f"solver must be 'sgd' or 'als', got {solver!r}")
        if solver == "als" and (factor_reg <= 0 or bias_reg <= 0):
            raise ValueError("ALS needs factor_reg > 0 and bias_reg > 0")
        self.n_factors = n_factors
        self.learning_rate = learning_rate
        self.factor_reg = factor_reg
        self.bias_reg = bias_reg
        self.batch_size = batch_size
        self.max_epochs = max_epochs
        self.tolerance = tolerance
        self.init_std = init_std
        self.seed = seed
        self.min_epochs = min_epochs
        self.patience = patience
        self.solver = solver
        self.lr_decay = lr_decay
        self.max_decays = max_decays
        self.converged = False

        self.global_mean = 0.0
        self.user_ids = pd.Index([], dtype=int)
        self.movie_ids = pd.Index([], dtype=int)
        self.user_bias = np.zeros(0)
        self.item_bias = np.zeros(0)
        self.user_factors = np.zeros((0, n_factors))
        self.item_factors = np.zeros((0, n_factors))
        self.history: list[dict] = []
        self._seen_rows_by_user: dict[int, np.ndarray] = {}

    # ----------------------------------------------------------------------------- training
    def fit(self, ratings: pd.DataFrame) -> None:
        self.global_mean = float(ratings["rating"].mean())
        self.user_ids = pd.Index(np.sort(ratings["user_id"].unique()))
        self.movie_ids = pd.Index(np.sort(ratings["movie_id"].unique()))
        users = self.user_ids.get_indexer(ratings["user_id"])
        items = self.movie_ids.get_indexer(ratings["movie_id"])
        values = ratings["rating"].to_numpy(dtype=float)

        rng = np.random.default_rng(self.seed)
        k = self.n_factors
        self.user_factors = rng.normal(0.0, self.init_std, (len(self.user_ids), k))
        self.item_factors = rng.normal(0.0, self.init_std, (len(self.movie_ids), k))
        self.user_bias = np.zeros(len(self.user_ids))
        self.item_bias = np.zeros(len(self.movie_ids))

        self.history = []
        self.converged = False
        best, epochs_without_progress = np.inf, 0
        learning_rate, decays = self.learning_rate, 0
        for epoch in range(1, self.max_epochs + 1):
            # Overflow is caught below as a non-finite J, with a clearer message.
            with np.errstate(over="ignore", invalid="ignore"):
                if self.solver == "sgd":
                    order = rng.permutation(len(values))
                    for start in range(0, len(order), self.batch_size):
                        batch = order[start : start + self.batch_size]
                        self._step(users[batch], items[batch], values[batch], learning_rate)
                else:
                    self._als_sweep(users, items, values)
                current = self._objective_rows(users, items, values)
            if not np.isfinite(current):
                raise FloatingPointError(f"Training diverged at epoch {epoch}; lower learning_rate")
            self.history.append(self._epoch_record(epoch, current, users, items, values))
            self.history[-1]["learning_rate"] = learning_rate if self.solver == "sgd" else None
            if current < best * (1 - self.tolerance):
                best, epochs_without_progress = current, 0
            else:
                epochs_without_progress += 1
            plateau = epochs_without_progress >= self.patience or current == 0
            if epoch >= self.min_epochs and plateau:
                if self.solver == "als" or decays >= self.max_decays:
                    self.converged = True
                    break
                learning_rate *= self.lr_decay  # SGD: smaller steps, smaller noise ball
                decays, epochs_without_progress = decays + 1, 0

        seen = pd.DataFrame({"user": users, "item": items}).groupby("user")["item"]
        self._seen_rows_by_user = {self.user_ids[row]: rows.to_numpy() for row, rows in seen}

    def _epoch_record(
        self, epoch: int, objective: float, users: np.ndarray, items: np.ndarray, values: np.ndarray
    ) -> dict:
        error = values - self._predict_rows(users, items)
        gradients = self.summed_gradients(users, items, values)
        gradient_norm = np.sqrt(sum(float((g**2).sum()) for g in gradients)) / len(values)
        dot = np.einsum("ij,ij->i", self.user_factors[users], self.item_factors[items])
        return {
            "epoch": epoch,
            "objective": objective,
            "train_rmse": float(np.sqrt(np.mean(error**2))),
            "gradient_norm": float(gradient_norm),  # ‖∇J‖, J = mean per-rating loss
            "factor_term_std": float(dot.std()),  # size of the taste term p_u·q_i
        }

    def _als_sweep(self, users: np.ndarray, items: np.ndarray, values: np.ndarray) -> None:
        """One exact block update of every user's (p_u, b_u), then every film's (q_i, b_i)."""
        self.user_factors, self.user_bias = self._solve_block(
            users,
            self.item_factors[items],
            values - self.global_mean - self.item_bias[items],
            len(self.user_ids),
        )
        self.item_factors, self.item_bias = self._solve_block(
            items,
            self.user_factors[users],
            values - self.global_mean - self.user_bias[users],
            len(self.movie_ids),
        )

    def _solve_block(
        self, rows: np.ndarray, other_factors: np.ndarray, target: np.ndarray, n_rows: int
    ) -> tuple[np.ndarray, np.ndarray]:
        """Ridge solution per row: (Σ z zᵀ + n Λ) x = Σ target · z, with z = [other, 1]."""
        k = self.n_factors
        z = np.hstack([other_factors, np.ones((len(rows), 1))])
        # S[r, n] = 1 if rating n belongs to row r, so S @ X sums X's rating rows per row.
        s = sparse.csr_matrix(
            (np.ones(len(rows)), (rows, np.arange(len(rows)))), shape=(n_rows, len(rows))
        )
        counts = np.asarray(s.sum(axis=1)).ravel()
        gram = np.stack([s @ (z * z[:, [a]]) for a in range(k + 1)], axis=1)  # Σ z zᵀ per row
        rhs = s @ (z * target[:, None])
        penalty = np.diag([self.factor_reg] * k + [self.bias_reg])
        solution = np.linalg.solve(gram + counts[:, None, None] * penalty, rhs[..., None])[..., 0]
        return solution[:, :k], solution[:, k]

    def summed_gradients(
        self, users: np.ndarray, items: np.ndarray, values: np.ndarray
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        """Σ of the per-rating gradients ∂ℓ/∂θ over the given ratings (rows, not ids).

        Returns gradients for (user_bias, item_bias, user_factors, item_factors), each the
        shape of the parameter. Users or films that do not appear get 0.
        """
        p, q = self.user_factors[users], self.item_factors[items]
        error = values - self._predict_rows(users, items)
        grad_user_bias = np.zeros_like(self.user_bias)
        grad_item_bias = np.zeros_like(self.item_bias)
        grad_user_factors = np.zeros_like(self.user_factors)
        grad_item_factors = np.zeros_like(self.item_factors)
        np.add.at(grad_user_bias, users, -error + self.bias_reg * self.user_bias[users])
        np.add.at(grad_item_bias, items, -error + self.bias_reg * self.item_bias[items])
        np.add.at(grad_user_factors, users, -error[:, None] * q + self.factor_reg * p)
        np.add.at(grad_item_factors, items, -error[:, None] * p + self.factor_reg * q)
        return grad_user_bias, grad_item_bias, grad_user_factors, grad_item_factors

    def _step(
        self, users: np.ndarray, items: np.ndarray, values: np.ndarray, learning_rate: float
    ) -> None:
        g_bu, g_bi, g_p, g_q = self.summed_gradients(users, items, values)
        self.user_bias -= learning_rate * g_bu
        self.item_bias -= learning_rate * g_bi
        self.user_factors -= learning_rate * g_p
        self.item_factors -= learning_rate * g_q

    def objective(self, ratings: pd.DataFrame) -> float:
        """J on `ratings` (all of them must be in the training data)."""
        users = self.user_ids.get_indexer(ratings["user_id"])
        items = self.movie_ids.get_indexer(ratings["movie_id"])
        if (users < 0).any() or (items < 0).any():
            raise ValueError("objective() needs users and films seen in training")
        return self._objective_rows(users, items, ratings["rating"].to_numpy(dtype=float))

    def _objective_rows(self, users: np.ndarray, items: np.ndarray, values: np.ndarray) -> float:
        error = values - self._predict_rows(users, items)
        p, q = self.user_factors[users], self.item_factors[items]
        per_rating = 0.5 * (
            error**2
            + self.factor_reg * ((p**2).sum(axis=1) + (q**2).sum(axis=1))
            + self.bias_reg * (self.user_bias[users] ** 2 + self.item_bias[items] ** 2)
        )
        return float(per_rating.mean())

    def _predict_rows(self, users: np.ndarray, items: np.ndarray) -> np.ndarray:
        dot = np.einsum("ij,ij->i", self.user_factors[users], self.item_factors[items])
        return self.global_mean + self.user_bias[users] + self.item_bias[items] + dot

    # ---------------------------------------------------------------------------- inference
    def predict(self, user_ids: pd.Series, movie_ids: pd.Series) -> np.ndarray:
        """Predicted rating per (user, film) pair; unseen user or film -> zero parameters.

        Not clipped: the evaluator clips to the rating scale for RMSE.
        """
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
        """Predicted rating of every training film (order of `movie_ids`) for one user."""
        scores = self.global_mean + self.item_bias.copy()
        row = self.user_ids.get_indexer([user_id])[0]
        if row >= 0:
            scores += self.user_bias[row] + self.item_factors @ self.user_factors[row]
        return scores

    def recommend(self, user_id: int, k: int) -> list[ScoredItem]:
        """Top k unseen films with a training rating (ties: lower movie_id first).

        A user not seen in training has p_u = 0 and b_u = 0, so the order is by b_i.
        """
        scores = self.scores(user_id)
        seen = self._seen_rows_by_user.get(user_id, np.array([], dtype=int))
        candidates = np.setdiff1d(np.arange(len(self.movie_ids)), seen)
        movie_ids = self.movie_ids.to_numpy()[candidates]
        order = np.lexsort((movie_ids, -scores[candidates]))[:k]
        return [
            ScoredItem(movie_id=int(movie_ids[i]), score=float(scores[candidates][i]))
            for i in order
        ]
