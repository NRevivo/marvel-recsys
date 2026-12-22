"""Platt calibration: turn a model's score into the probability that the user likes the film.

Models speak different languages: MF gives stars, content gives a cosine, popularity a count.
Adding them is meaningless until they share a unit. The unit here is a probability:

    P(liked | z) = σ(a·z + b) = 1 / (1 + exp(−(a·z + b)))        z = normalized score

`a` (slope) says how much the score tells us: a useless score gets a ≈ 0 and then hardly moves
the blend, whatever its original scale. `b` (intercept) is the base rate at z = 0. Both are
fitted by maximum likelihood on past recommendations:

    L(a, b) = −Σ [y log p + (1 − y) log(1 − p)] + ½ ridge·a²

L is convex, so Newton's method finds its minimum in a few steps:
    gradient = Xᵀ(p − y),   Hessian = Xᵀ diag(p(1 − p)) X,   X = [z, 1]
"""

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class PlattCalibrator:
    slope: float
    intercept: float

    def __call__(self, z: np.ndarray) -> np.ndarray:
        return sigmoid(self.slope * z + self.intercept)


def sigmoid(x: np.ndarray) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-x))


def fit_platt(
    z: np.ndarray, liked: np.ndarray, ridge: float = 1e-3, max_steps: int = 100
) -> PlattCalibrator:
    """Maximum-likelihood slope and intercept. Needs both liked and not-liked examples."""
    y = np.asarray(liked, dtype=float)
    if len(y) == 0 or y.min() == y.max():
        raise ValueError("Calibration needs both liked and not-liked examples")
    x = np.column_stack([z, np.ones(len(y))])
    penalty = np.array([ridge, 0.0])
    base_rate = y.mean()
    theta = np.array([0.0, np.log(base_rate / (1 - base_rate))])
    for _ in range(max_steps):
        p = sigmoid(x @ theta)
        gradient = x.T @ (p - y) + penalty * theta
        hessian = (x * (p * (1 - p))[:, None]).T @ x + np.diag(penalty)
        step = np.linalg.solve(hessian, gradient)
        theta = theta - step
        if np.abs(step).max() < 1e-10:
            return PlattCalibrator(slope=float(theta[0]), intercept=float(theta[1]))
    raise RuntimeError("Platt calibration did not converge")


def calibration_error(p: np.ndarray, liked: np.ndarray, bins: int = 10) -> float:
    """Expected calibration error: |mean predicted − observed rate|, averaged over equal-size
    bins of p. 0 = when the model says 10%, 10% are liked."""
    order = np.argsort(p, kind="stable")
    gaps = [
        len(part) * abs(p[part].mean() - liked[part].mean())
        for part in np.array_split(order, bins)
        if len(part)
    ]
    return float(sum(gaps) / len(p))
