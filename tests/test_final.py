import json

import numpy as np
import pandas as pd
import pytest

from recsys.evaluation.final import (
    changed_files,
    compare,
    fingerprint,
    holm,
    judge,
    sign_flip_p_value,
    verdict,
    window_data,
)
from recsys.evaluation.protocol import make_evaluation_data
from recsys.pipeline import REPO_ROOT

STATISTICS = {"alpha": 0.025, "permutations": 2000, "resamples": 1000, "seed": 1}


def test_sign_flip_counts_the_arrangements():
    # Three users, each better by 1: only 1 of the 8 sign patterns is as good, so p is near 1/8.
    assert sign_flip_p_value(np.ones(3), 20_000, seed=0) == pytest.approx(1 / 8, abs=0.01)
    assert sign_flip_p_value(np.zeros(10), 100, seed=0) == 1.0


def test_sign_flip_is_wrong_as_often_as_it_says():
    rng = np.random.default_rng(0)
    found = [sign_flip_p_value(rng.normal(size=60), 400, seed) < 0.05 for seed in range(400)]
    assert 0.02 < np.mean(found) < 0.08


def test_the_margin_allows_slightly_worse_and_nothing_more():
    rng = np.random.default_rng(0)
    base = rng.uniform(size=800)
    slightly, clearly = base - 0.002 + rng.normal(0, 0.05, (2, 800)) * 1.0
    clearly = clearly - 0.03
    assert compare(slightly, base, 0.01, STATISTICS).p_value < 0.025
    assert compare(slightly, base, 0.0, STATISTICS).p_value > 0.025
    assert compare(clearly, base, 0.01, STATISTICS).p_value > 0.9
    result = compare(slightly, base, 0.0, STATISTICS)
    assert result.low < result.difference < result.high


def test_holm_on_a_known_example():
    adjusted = holm({"a": 0.01, "b": 0.04, "c": 0.03, "d": 0.005})
    assert adjusted == pytest.approx({"d": 0.02, "a": 0.03, "c": 0.06, "b": 0.06})
    assert holm({"a": 0.9, "b": 0.8}) == {"b": 1.0, "a": 1.0}


def test_every_outcome_has_a_verdict():
    names = ("beats_popularity", "beats_bias", "keeps_mf_quality", "beats_content_with_new_films")
    every = dict.fromkeys(names, True)
    assert verdict(every) == "confirmed"
    assert verdict(every | {"keeps_mf_quality": False}) == "partly confirmed"
    assert verdict(every | {"beats_bias": False}) == "not confirmed"


def test_judge_uses_the_scenario_of_each_comparison():
    rng = np.random.default_rng(0)
    low, high = rng.uniform(0, 0.4, 300), rng.uniform(0.5, 1, 300)
    names = ("beats_popularity", "beats_bias", "keeps_mf_quality", "beats_content_with_new_films")
    protocol = {
        "candidate": "ours",
        "statistics": STATISTICS,
        "comparisons": {n: {"scenario": "T0", "baseline": "other", "margin": 0.0} for n in names},
    }
    protocol["comparisons"]["beats_content_with_new_films"]["scenario"] = "T1"
    scores = {"T0": {"ours": high, "other": low}, "T1": {"ours": low, "other": high}}
    result = judge(scores, protocol)
    passed = {name: c["passed"] for name, c in result["comparisons"].items()}
    assert passed == dict.fromkeys(names, True) | {"beats_content_with_new_films": False}
    assert result["verdict"] == "partly confirmed"


def test_the_rehearsal_sees_exactly_the_validation_data():
    rng = np.random.default_rng(0)
    days = pd.date_range("2018-01-01", "2023-06-01", periods=3000)
    ratings = pd.DataFrame(
        {
            "user_id": rng.integers(0, 60, 3000),
            "movie_id": rng.integers(0, 12, 3000),
            "rating": rng.integers(1, 6, 3000).astype(float),
            "timestamp": days.astype("datetime64[s]").astype("int64"),
        }
    ).drop_duplicates(["user_id", "movie_id"])
    ratings = ratings.sample(frac=1, random_state=0)  # like the real file: not in order of time
    released = pd.Series(pd.date_range("2017-01-01", "2023-01-01", periods=12), index=range(12))
    rules = {"min_user_ratings": 2, "min_movie_ratings": 2}
    window = {"start": "2021-07-01", "end": "2022-07-01"}
    end = pd.Timestamp(window["end"]).timestamp()
    for mode in ("window_start", "window_end"):
        usual = make_evaluation_data(
            ratings, "2021-07-01", "2022-07-01", **rules, release_dates=released, availability=mode
        )
        ours = window_data(ratings[ratings["timestamp"] < end], released, window, rules, mode)
        assert ours.history.reset_index(drop=True).equals(usual.history.reset_index(drop=True))
        assert ours.target.reset_index(drop=True).equals(usual.target.reset_index(drop=True))
        assert ours.candidate_movie_ids == usual.candidate_movie_ids
    with pytest.raises(ValueError, match="after the window"):
        window_data(ratings, released, window, rules, "window_end")


def test_a_changed_new_or_missing_file_is_found(tmp_path):
    for name in ("a.yaml", "b.yaml"):
        (tmp_path / name).write_text(name)
    frozen = tmp_path / "frozen.json"
    frozen.write_text(json.dumps({"files": fingerprint(tmp_path, ["*.yaml"])}))
    assert changed_files(frozen, fingerprint(tmp_path, ["*.yaml"])) == []
    (tmp_path / "a.yaml").write_text("other")
    (tmp_path / "b.yaml").rename(tmp_path / "c.yaml")
    assert changed_files(frozen, fingerprint(tmp_path, ["*.yaml"])) == [
        "a.yaml",
        "b.yaml",
        "c.yaml",
    ]
    with pytest.raises(FileNotFoundError):
        fingerprint(tmp_path, ["*.csv"])


def test_the_test_set_is_locked(tmp_path, monkeypatch):
    """Only the check runs here, on temporary files; nothing in this test can score anything."""
    monkeypatch.syspath_prepend(str(REPO_ROOT / "scripts"))
    import final_evaluation as script

    monkeypatch.setattr(script, "FROZEN_PATH", tmp_path / "frozen.json")
    monkeypatch.setattr(script, "result_path", lambda run: tmp_path / f"{run}.json")
    (tmp_path / "frozen.json").write_text(json.dumps({"frozen_at": "monday", "files": {}}))
    rehearsal = {"frozen_at": "monday", "reproduced": True}

    with pytest.raises(SystemExit, match="--rehearsal"):
        script.check_test_may_run()
    for change, reason in (
        ({"frozen_at": "sunday"}, "--rehearsal"),  # rehearsed, then changed and frozen again
        ({"reproduced": False}, "did not reproduce"),
        ({}, "Commit"),  # the temporary frozen.json is in no commit
    ):
        (tmp_path / "rehearsal.json").write_text(json.dumps(rehearsal | change))
        with pytest.raises(SystemExit, match=reason):
            script.check_test_may_run()
    (tmp_path / "test.json").write_text("{}")
    with pytest.raises(SystemExit, match="scored once"):
        script.check_test_may_run()
    with pytest.raises(SystemExit, match="scored"):
        script.freeze({})


def test_the_files_behind_the_final_result_never_change():
    """The test set was scored once, with these files. data/ is not in git: checked if there."""
    frozen = json.loads((REPO_ROOT / "configs/final/frozen.json").read_text())["files"]
    present = [name for name in frozen if (REPO_ROOT / name).exists()]
    missing = set(frozen) - set(present)
    assert all(name.startswith("data/") for name in missing)
    assert fingerprint(REPO_ROOT, present) == {name: frozen[name] for name in present}
