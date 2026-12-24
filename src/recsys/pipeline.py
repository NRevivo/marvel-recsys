"""Shared setup for every script: configs, data, content vectors and the model registry.

Scripts used to rebuild this on their own; one copy means every experiment sees exactly the
same data and the same model settings.
"""

from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from recsys.evaluation.protocol import EvaluationData, make_evaluation_data
from recsys.evaluation.rolling import RollingStep, make_rolling_steps
from recsys.features.content import build_content_vectors_from_files, zero_vector_titles
from recsys.models.base import Recommender, ScoredItem
from recsys.models.bias import BiasBaseline
from recsys.models.calibration import PlattCalibrator
from recsys.models.content import ContentRecommender
from recsys.models.hybrid import HybridComponents, HybridRecommender, HybridWeights
from recsys.models.item_knn import ItemKNN
from recsys.models.mf import MatrixFactorization
from recsys.models.popularity import PopularityRecommender
from recsys.models.torch_mf import TorchMF
from recsys.models.two_tower import TwoTowerRecommender

REPO_ROOT = Path(__file__).resolve().parents[2]
LOCK_PATH = REPO_ROOT / "data" / "reports" / ".experiment.lock"
SCENARIOS = {"T0": "window_start", "T1": "window_end"}
RATING_MODELS = (
    "Bias baseline",
    "Item-based CF",
    "MF NumPy (SGD)",
    "MF NumPy (ALS)",
    "MF PyTorch (MSE)",
)


def load_config(name: str) -> dict:
    return yaml.safe_load((REPO_ROOT / "configs" / f"{name}.yaml").read_text())


def load_ratings_and_catalog() -> tuple[pd.DataFrame, pd.DataFrame]:
    processed_dir = REPO_ROOT / load_config("data")["processed_dir"]
    return (
        pd.read_parquet(processed_dir / "marvel_ratings.parquet"),
        pd.read_parquet(processed_dir / "catalog.parquet"),
    )


def release_dates_by_movie_id(catalog: pd.DataFrame) -> pd.Series:
    films = catalog.dropna(subset=["movie_id"])
    return pd.Series(
        films["release_date"].to_numpy(), index=films["movie_id"].astype(int), name="release_date"
    )


def title_vectors(catalog: pd.DataFrame) -> pd.DataFrame:
    """Content vectors of the whole catalog, series included, indexed by imdb_id."""
    vectors = build_content_vectors_from_files(
        catalog, REPO_ROOT / "resources" / "marvel", load_config("content")
    )
    empty = zero_vector_titles(vectors)
    if empty:
        titles = catalog.set_index("imdb_id").loc[empty, "title"].tolist()
        print(f"WARNING: {len(empty)} titles have a zero content vector: {titles}")
    return vectors


def film_vectors_by_movie_id(catalog: pd.DataFrame) -> pd.DataFrame:
    """Content vectors of the MovieLens films only, indexed by movie_id.

    Vectors are built over the whole catalog (series included) so every title shares one
    scale; only films with a MovieLens id can be scored against MovieLens ratings.
    """
    vectors = title_vectors(catalog)
    films = catalog.dropna(subset=["movie_id"])
    film_vectors = vectors.loc[films["imdb_id"]]
    film_vectors.index = pd.Index(films["movie_id"].astype(int), name="movie_id")
    return film_vectors


def validation_data(
    ratings: pd.DataFrame, release_dates: pd.Series, availability: str
) -> EvaluationData:
    """The validation run (history = train). The test set cannot be reached from here."""
    data_config, eval_config = load_config("data"), load_config("evaluation")
    return make_evaluation_data(
        ratings,
        eval_config["validation_start"],
        eval_config["test_start"],
        data_config["min_user_ratings"],
        data_config["min_movie_ratings"],
        release_dates=release_dates,
        availability=availability,
    )


def make_bias_baseline() -> BiasBaseline:
    return BiasBaseline(**load_config("bias"))


def make_item_knn() -> ItemKNN:
    return ItemKNN(make_bias_baseline(), **load_config("item_knn"))


def make_two_tower(catalog: pd.DataFrame, settings: dict) -> TwoTowerRecommender:
    """The two-tower model on the same content vectors as the content-based model.

    `settings`: arguments of TwoTowerRecommender, plus `use_features` (false: ids only).
    """
    settings = dict(settings)
    use_features = settings.pop("use_features")
    return TwoTowerRecommender(
        release_dates_by_movie_id(catalog),
        film_vectors_by_movie_id(catalog) if use_features else None,
        relevant_rating=load_config("evaluation")["relevant_rating"],
        **settings,
    )


class FitOnce:
    """A model that ignores a second `fit` on the very same table.

    The hybrids and the single-model rows of the results table use the same MF, content, bias
    and popularity models; this lets them share one fit without knowing about each other.
    """

    def __init__(self, model) -> None:
        self._model = model
        self._fitted_on: pd.DataFrame | None = None

    def fit(self, ratings: pd.DataFrame) -> None:
        if self._fitted_on is not ratings:
            self._model.fit(ratings)
            self._fitted_on = ratings

    def __getattr__(self, name: str):
        if name == "_model" or name.startswith("__"):  # asked by pickle before _model exists
            raise AttributeError(name)
        return getattr(self._model, name)


def make_hybrid_components(film_vectors: pd.DataFrame, relevant_rating: float) -> HybridComponents:
    """MF is the ALS solution: the same objective as SGD, but at a stationary point, with no
    dependence on step size, and in half the time."""
    return HybridComponents(
        mf=FitOnce(MatrixFactorization(**load_config("mf"), solver="als")),
        bias=FitOnce(make_bias_baseline()),
        content=FitOnce(
            ContentRecommender(
                film_vectors, PopularityRecommender(relevant_rating), relevant_rating
            )
        ),
        popularity=FitOnce(PopularityRecommender(min_rating=relevant_rating)),
    )


def make_hybrids(components: HybridComponents) -> dict[str, HybridRecommender]:
    """The fixed and the adaptive hybrid of configs/hybrid.yaml."""
    config = load_config("hybrid")
    calibrators = load_calibrators(config)
    return {
        label: HybridRecommender(
            components, calibrators, HybridWeights(**config[key]), config["new_user_component"]
        )
        for label, key in (("Hybrid (fixed)", "fixed"), ("Hybrid (adaptive)", "adaptive"))
    }


def make_hybrid_ablations(components: HybridComponents) -> dict[str, HybridRecommender]:
    """The adaptive hybrid with one part switched off (or changed) at a time."""
    config = load_config("hybrid")
    full = HybridWeights(**config["adaptive"])
    variants = {
        "Full adaptive": full,
        # Tuning chose item_prior 0 (a switch at the first rating); this is the gradual version.
        "gradual item trust (prior 10)": replace(full, item_prior=10.0),
        "no user-history trust": replace(full, user_prior=0.0),
        "no MF (bias instead)": replace(full, use_mf=False),
        "no content on rated films": replace(full, cf_weight=1.0),
        "no content on new films": replace(full, new_films="constant"),
        "no content at all": replace(full, cf_weight=1.0, new_films="constant"),
        "no new-release curve": replace(full, new_films="shared"),
        "no calibration (min-max)": replace(full, calibrated=False),
    }
    calibrators = load_calibrators(config)
    return {
        name: HybridRecommender(components, calibrators, weights, config["new_user_component"])
        for name, weights in variants.items()
    }


def load_calibrators(hybrid_config: dict) -> dict[str, PlattCalibrator]:
    return {name: PlattCalibrator(**c) for name, c in hybrid_config["calibration"].items()}


def build_models(
    catalog: pd.DataFrame, relevant_rating: float, components: HybridComponents | None = None
) -> dict[str, Callable[[], Recommender]]:
    """Every model of the results table. Adding a model = adding one entry here."""
    film_vectors = film_vectors_by_movie_id(catalog)
    components = components or make_hybrid_components(film_vectors, relevant_rating)
    hybrids = make_hybrids(components)
    return {
        "Popularity (liked count)": lambda: components.popularity,
        "Popularity (rating count)": lambda: PopularityRecommender(min_rating=None),
        "Bias baseline": lambda: components.bias,
        "Content-based": lambda: components.content,
        "Item-based CF": make_item_knn,
        "MF NumPy (SGD)": lambda: MatrixFactorization(**load_config("mf")),
        "MF NumPy (ALS)": lambda: components.mf,
        "MF PyTorch (MSE)": lambda: TorchMF(loss="mse", **load_config("torch_mf_mse")),
        "MF PyTorch (BPR)": lambda: TorchMF(
            loss="bpr",
            release_dates=release_dates_by_movie_id(catalog),
            **load_config("torch_mf_bpr"),
        ),
        "Two-Tower": lambda: make_two_tower(catalog, load_config("two_tower")),
        **{label: lambda label=label: hybrids[label] for label in hybrids},
    }


def rolling_steps(
    ratings: pd.DataFrame, release_dates: pd.Series, window: str, only: int | None = None
) -> list[RollingStep]:
    """Steps of one window of configs/rolling.yaml, such as "validation" or "tuning".

    `only`: build just that step (a job that fits one month does not need the other 11).
    """
    config, eval_config = load_config("rolling"), load_config("evaluation")
    limits = config["windows"][window]
    if pd.Timestamp(limits["end"]) > pd.Timestamp(eval_config["test_start"]):
        raise ValueError("A rolling window must end before the test set starts")
    return make_rolling_steps(
        ratings,
        release_dates,
        limits["start"],
        limits["end"],
        load_config("data")["min_user_ratings"],
        config["min_movie_ratings"],
        eval_config["relevant_rating"],
        config["step_months"],
        only,
    )


class AlreadyFitted:
    """Wraps a fitted model so the evaluators can call fit() without refitting it."""

    def __init__(self, model) -> None:
        self.model = model

    def fit(self, ratings: pd.DataFrame) -> None:
        pass

    def recommend(self, user_id: int, k: int) -> list[ScoredItem]:
        return self.model.recommend(user_id, k)

    def predict(self, user_ids: pd.Series, movie_ids: pd.Series) -> np.ndarray:
        return self.model.predict(user_ids, movie_ids)
