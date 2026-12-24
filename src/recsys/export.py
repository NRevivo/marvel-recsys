"""Turn fitted offline models into the artifact the server loads (recsys/serving/artifact.py).

This is the only place that knows both sides: the training code (pandas, MF, configs) and the
artifact format. The serving code never imports it.
"""

import hashlib
import subprocess

import numpy as np
import pandas as pd

from recsys.data.ratings import filter_until_stable
from recsys.evaluation.protocol import drop_pre_release_ratings
from recsys.models.hybrid import HybridComponents
from recsys.pipeline import (
    REPO_ROOT,
    load_config,
    load_ratings_and_catalog,
    release_dates_by_movie_id,
)
from recsys.serving.artifact import ModelArtifact

PICK_RATING = 5.0  # a picked title counts as a 5-star rating, as in scripts/evaluate_picks.py
DATASET = {
    "name": "MovieLens 32M (ml-32m), Marvel films only",
    "citation": (
        "F. Maxwell Harper and Joseph A. Konstan. 2015. The MovieLens Datasets: History and "
        "Context. ACM Transactions on Interactive Intelligent Systems 5, 4: 19:1-19:19."
    ),
    "terms": (
        "Derived from MovieLens 32M: non-commercial use only, same conditions when "
        "redistributed, no endorsement by the University of Minnesota or GroupLens."
    ),
}


def load_training_history(cutoff: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(training ratings before `cutoff`, catalog), with the cleaning rules of the protocol.

    Ratings on or after the cutoff are dropped before anything else looks at the table, and a
    cutoff inside the test window is refused: serving must not consume the test set before the
    one final evaluation.
    """
    test_start = load_config("evaluation")["test_start"]
    if pd.Timestamp(cutoff) > pd.Timestamp(test_start):
        raise ValueError(f"Training cutoff {cutoff} is after the test set starts ({test_start})")
    ratings, catalog = load_ratings_and_catalog()
    ratings = ratings[ratings["timestamp"] < pd.Timestamp(cutoff, tz="UTC").timestamp()]
    ratings, _ = drop_pre_release_ratings(ratings, release_dates_by_movie_id(catalog))
    rules = load_config("data")
    history, _ = filter_until_stable(ratings, rules["min_user_ratings"], rules["min_movie_ratings"])
    return history, catalog


def build_artifact(
    components: HybridComponents,
    history: pd.DataFrame,
    catalog: pd.DataFrame,
    vectors: pd.DataFrame,
    cutoff: str,
) -> ModelArtifact:
    """The fixed hybrid as arrays. `components` must be fitted on `history`.

    `vectors`: content vectors of every catalog title, indexed by imdb_id.
    """
    mf, bias = components.mf, components.bias
    hybrid, content = load_config("hybrid"), load_config("content")
    titles = _titles_in_row_order(catalog, mf.movie_ids)
    rated_ids = [t["movie_id"] for t in titles if t["rated"]]
    if rated_ids != mf.movie_ids.tolist():
        raise ValueError("A rated film is missing from the catalog")
    raw = vectors.loc[[t["imdb_id"] for t in titles]].to_numpy(dtype=float)
    lengths = np.linalg.norm(raw, axis=1, keepdims=True)
    counts = history.groupby("movie_id").size().loc[rated_ids].to_numpy(dtype=float)
    manifest = {
        "exported_at": pd.Timestamp.now(tz="UTC").isoformat(timespec="seconds"),
        "code_version": _code_version(),
        "model": {
            "name": "fixed_hybrid",
            "cf_weight": hybrid["fixed"]["cf_weight"],
            "new_user_component": hybrid["new_user_component"],
            "pick_rating": PICK_RATING,
            "relevant_rating": components.popularity.min_rating,
            "mf": {
                "solver": mf.solver,
                "n_factors": mf.n_factors,
                "factor_reg": mf.factor_reg,
                "bias_reg": mf.bias_reg,
                "seed": mf.seed,
                "global_mean": mf.global_mean,
            },
            "bias_baseline": load_config("bias"),
        },
        # All five curves of configs/hybrid.yaml. The scorer uses mf, bias and content.
        "calibration": hybrid["calibration"],
        "training": {
            "cutoff": cutoff,  # exclusive: every rating is earlier than this day (UTC)
            "last_rating": _day(history["timestamp"].max()),
            "num_ratings": len(history),
            "num_users": int(history["user_id"].nunique()),
            "num_rated_titles": len(rated_ids),
            "min_user_ratings": load_config("data")["min_user_ratings"],
            "min_movie_ratings": load_config("data")["min_movie_ratings"],
            "mf_converged": bool(mf.converged),
            "mf_sweeps": len(mf.history),
            "mf_gradient_norm": mf.history[-1]["gradient_norm"],
            "test_set": f"not used (starts {load_config('evaluation')['test_start']})",
        },
        "dataset": DATASET
        | {
            "training_ratings_sha256": _table_hash(history),
            "catalog_sha256": _table_hash(catalog.drop(columns=["imdb_rating", "imdb_votes"])),
            "characters_sha256": _file_hash("characters.json"),
            "style_scores_sha256": _file_hash("style_scores.csv"),
        },
        "feature_schema": {
            "content_features": vectors.columns.tolist(),
            "row_scaling": "unit length",
            "settings": content,
            "normalization": "z-score per request over rated titles",
        },
        "titles": titles,
    }
    return ModelArtifact(
        manifest=manifest,
        item_factors=mf.item_factors.copy(),
        mf_item_bias=mf.item_bias.copy(),
        baseline_bias=bias.item_bias.loc[rated_ids].to_numpy(dtype=float),
        content=raw / np.where(lengths == 0, 1, lengths),
        item_counts=counts,
    )


def _titles_in_row_order(catalog: pd.DataFrame, rated_movie_ids: pd.Index) -> list[dict]:
    """Rated films by movie_id (the order of the MF arrays, which also decides ties), then
    MovieLens films without ratings, then titles MovieLens does not have."""
    rated = set(rated_movie_ids)
    titles = [
        {
            "imdb_id": row.imdb_id,
            "movie_id": None if pd.isna(row.movie_id) else int(row.movie_id),
            "title": row.title,
            "kind": row.kind,
            "rated": not pd.isna(row.movie_id) and int(row.movie_id) in rated,
        }
        for row in catalog.itertuples(index=False)
    ]
    return sorted(
        titles, key=lambda t: (not t["rated"], t["movie_id"] or float("inf"), t["imdb_id"])
    )


def _day(unix_seconds: float) -> str:
    return pd.Timestamp(unix_seconds, unit="s").strftime("%Y-%m-%d")


def _table_hash(table: pd.DataFrame) -> str:
    """Fingerprint of a table's values, independent of the file format it is stored in."""
    return hashlib.sha256(table.to_csv(index=False).encode()).hexdigest()


def _file_hash(name: str) -> str:
    return hashlib.sha256((REPO_ROOT / "resources" / "marvel" / name).read_bytes()).hexdigest()


def _code_version() -> str:
    """Git commit, with "-dirty" when tracked files differ from it."""
    command = ["git", "describe", "--always", "--dirty", "--exclude=*", "--abbrev=12"]
    result = subprocess.run(command, cwd=REPO_ROOT, capture_output=True, text=True, check=False)
    return result.stdout.strip() or "unknown"
