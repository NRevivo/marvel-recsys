"""The final evaluation: its statistics, its verdict and the lock around the test set.

In T0 and T1 every user gets one list, so users are the independent units: tests and intervals
work on one number per user, the NDCG@5 of the candidate minus the NDCG@5 of the baseline.
"""

import hashlib
import json
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from recsys.evaluation.protocol import EvaluationData, make_evaluation_data
from recsys.evaluation.rolling import clustered_bootstrap


# --------------------------------------------------------------------------------- statistics
@dataclass(frozen=True)
class Comparison:
    difference: float
    low: float  # 95% bootstrap interval
    high: float
    margin: float
    p_value: float  # one-sided: is the difference above -margin?


def compare(
    candidate: np.ndarray, baseline: np.ndarray, margin: float, statistics: dict
) -> Comparison:
    """Paired comparison of two models on the same users."""
    difference = np.asarray(candidate) - np.asarray(baseline)
    users = np.arange(len(difference))
    low, high = clustered_bootstrap(
        difference, np.ones(len(users)), users, statistics["resamples"], seed=statistics["seed"]
    )
    p_value = sign_flip_p_value(difference + margin, statistics["permutations"], statistics["seed"])
    return Comparison(float(difference.mean()), low, high, margin, p_value)


def sign_flip_p_value(difference: np.ndarray, permutations: int, seed: int) -> float:
    """One-sided paired permutation test of mean(difference) > 0.

    If the two models were equally good, swapping them for any user would change nothing but the
    sign of that user's difference. So: flip random signs many times, and count how often
    chance gives a mean at least as high as the real one. The +1 counts the real one itself, so
    the p-value is never 0.
    """
    rng = np.random.default_rng(seed)
    observed = difference.mean()
    at_least, left = 0, permutations
    while left:
        size = min(left, 500)  # 500 at a time keeps memory small
        signs = rng.integers(0, 2, size=(size, len(difference))) * 2 - 1
        # The tolerance keeps equal means equal in spite of rounding.
        at_least += int(((signs @ difference) / len(difference) >= observed - 1e-12).sum())
        left -= size
    return (at_least + 1) / (permutations + 1)


def holm(p_values: dict[str, float]) -> dict[str, float]:
    """Holm-adjusted p-values: the smallest times m, the next times m - 1, never decreasing.

    Keeps the chance of even one false "yes" among the m comparisons below alpha.
    """
    adjusted, highest = {}, 0.0
    ordered = sorted(p_values.items(), key=lambda item: item[1])
    for rank, (name, p_value) in enumerate(ordered):
        highest = max(highest, min(1.0, p_value * (len(ordered) - rank)))
        adjusted[name] = highest
    return adjusted


def verdict(passed: dict[str, bool]) -> str:
    """The conclusion for every possible outcome, fixed in advance."""
    if all(passed.values()):
        return "confirmed"
    if passed["beats_popularity"] and passed["beats_bias"]:
        return "partly confirmed"
    return "not confirmed"


def judge(scores: dict[str, dict[str, np.ndarray]], protocol: dict) -> dict:
    """All confirmatory comparisons. `scores`: scenario -> model -> NDCG@5 per user."""
    results = {
        name: compare(
            scores[c["scenario"]][protocol["candidate"]],
            scores[c["scenario"]][c["baseline"]],
            c["margin"],
            protocol["statistics"],
        )
        for name, c in protocol["comparisons"].items()
    }
    adjusted = holm({name: result.p_value for name, result in results.items()})
    passed = {name: p < protocol["statistics"]["alpha"] for name, p in adjusted.items()}
    return {
        "comparisons": {
            name: protocol["comparisons"][name]
            | asdict(result)
            | {"p_adjusted": adjusted[name], "passed": passed[name]}
            for name, result in results.items()
        },
        "verdict": verdict(passed),
    }


# --------------------------------------------------------------------------------------- data
def window_data(
    ratings: pd.DataFrame, release_dates: pd.Series, window: dict, rules: dict, availability: str
) -> EvaluationData:
    """History before the window, target inside it. The rehearsal and the test both use this.

    Ratings from the end of the window on must already be gone (the script does not read them).
    """
    if (ratings["timestamp"] >= pd.Timestamp(window["end"]).timestamp()).any():
        raise ValueError("There are ratings from after the window")
    return make_evaluation_data(
        ratings,
        # Before every rating, so the history stays in one piece and in the order of the file.
        # Models trained with SGD shuffle rows by position: another order, slightly other models.
        validation_start="1900-01-01",
        test_start=window["start"],
        min_user_ratings=rules["min_user_ratings"],
        min_movie_ratings=rules["min_movie_ratings"],
        final=True,
        release_dates=release_dates,
        test_end=window["end"],
        availability=availability,
    )


# --------------------------------------------------------------------------------------- lock
def fingerprint(root: Path, patterns: list[str]) -> dict[str, str]:
    """SHA-256 of every file that matches. A pattern without files is a mistake."""
    hashes = {}
    for pattern in patterns:
        files = sorted(p for p in root.glob(pattern) if p.is_file() and p.name[0] != ".")
        if not files:
            raise FileNotFoundError(f"Nothing matches {pattern}")
        for path in files:
            hashes[str(path.relative_to(root))] = hashlib.sha256(path.read_bytes()).hexdigest()
    return hashes


def changed_files(frozen_path: Path, now: dict[str, str]) -> list[str]:
    """Files that are different, new or missing since the freeze."""
    frozen = json.loads(frozen_path.read_text())["files"]
    return sorted(name for name in frozen | now if frozen.get(name) != now.get(name))
