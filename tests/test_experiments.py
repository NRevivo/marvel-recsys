"""The committed experiment configs still describe the reported runs, and stay off the test set."""

import json
import sys

import pandas as pd
import pytest

from recsys import pipeline
from recsys.models.mf import MatrixFactorization
from recsys.models.torch_mf import TorchMF

sys.path.insert(0, str(pipeline.REPO_ROOT / "scripts"))
from run_experiments import EXPERIMENTS, planned_runs  # noqa: E402


@pytest.mark.parametrize("name", EXPERIMENTS)
def test_every_planned_run_has_a_reported_reference_and_valid_settings(name):
    config = pipeline.load_config(f"experiments/{name}")
    reference = json.loads((pipeline.REPO_ROOT / "reports/reference" / f"{name}.json").read_text())
    runs = planned_runs(config)
    assert set(runs) == set(reference)
    model = MatrixFactorization if config["model"] == "numpy_mf" else TorchMF
    for settings in runs.values():
        model(**settings)


def test_the_chosen_mf_config_is_one_of_the_searched_ones():
    runs = planned_runs(pipeline.load_config("experiments/mf_search"))
    assert {**pipeline.load_config("mf"), "solver": "sgd"} == runs["sgd_k32_l0.1_s42"]


def test_a_rolling_window_cannot_reach_the_test_set(monkeypatch):
    config = pipeline.load_config("rolling")
    config["windows"]["validation"]["end"] = "2022-08-01"
    original = pipeline.load_config
    monkeypatch.setattr(
        pipeline, "load_config", lambda name: config if name == "rolling" else original(name)
    )
    with pytest.raises(ValueError, match="test set"):
        pipeline.rolling_steps(pd.DataFrame(), pd.Series(dtype="datetime64[ns]"), "validation")


def test_the_tuning_window_ends_before_validation_starts():
    tuning = pipeline.load_config("rolling")["windows"]["tuning"]
    assert tuning["end"] <= pipeline.load_config("evaluation")["validation_start"]


def test_fit_once_fits_again_only_for_a_new_table():
    class Counter:
        fits = 0

        def fit(self, ratings):
            self.fits += 1

    model, table = pipeline.FitOnce(Counter()), pd.DataFrame({"a": [1]})
    model.fit(table)
    model.fit(table)
    assert model.fits == 1
    model.fit(table.copy())
    assert model.fits == 2
