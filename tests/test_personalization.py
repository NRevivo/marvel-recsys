"""Rules of the proposed page (scripts/evaluate_personalization.py), on a hand-made artifact."""

import sys

import numpy as np
import pytest

from recsys.pipeline import REPO_ROOT, load_config
from recsys.serving.artifact import ModelArtifact
from recsys.serving.scorer import HybridScorer

sys.path.insert(0, str(REPO_ROOT / "scripts"))
from evaluate_personalization import Ranker, shelves  # noqa: E402

RATED, TITLES, SIZE = 12, 16, 3


@pytest.fixture(scope="module")
def ranker():
    rng = np.random.default_rng(3)
    # Two worlds that share no character: even rows and odd rows.
    content = np.zeros((TITLES, 6))
    content[::2, :3] = rng.random((8, 3))
    content[1::2, 3:] = rng.random((8, 3))
    ids = [f"tt{i}" for i in range(TITLES)]
    manifest = {
        "model": {
            "name": "fixed_hybrid", "new_user_component": "bias", "cf_weight": 0.8,
            "pick_rating": 5.0,
            "mf": {"n_factors": 2, "factor_reg": 0.1, "bias_reg": 0.02, "global_mean": 3.5},
        },
        "calibration": load_config("hybrid")["calibration"],
        "titles": [{"imdb_id": i} for i in ids],
    }  # fmt: skip
    artifact = ModelArtifact(
        manifest, rng.normal(size=(RATED, 2)), rng.normal(size=RATED), rng.normal(size=RATED),
        content / np.linalg.norm(content, axis=1, keepdims=True), np.ones(RATED),
    )  # fmt: skip
    return Ranker(HybridScorer(artifact), ids)


@pytest.mark.parametrize("picks", [[0], [0, 1, 2], [0, 14], [13, 15]])
def test_the_hybrid_list_is_the_served_one_and_titles_appear_once(ranker, picks):
    rows = np.array(picks)
    page = shelves(ranker, rows, SIZE)
    served = ranker.scorer.recommend([f"tt{r}" for r in picks], k=SIZE)
    assert [f"tt{r}" for r in page["top_picks"]] == [r.title_id for r in served.ranked]
    shown = [r for shelf in page.values() for r in shelf]
    assert len(shown) == len(set(shown)) and not set(shown) & set(picks)


def test_each_shelf_keeps_its_promise(ranker):
    page = shelves(ranker, np.array([0, 2]), SIZE)  # only the even world
    assert page["related"] and all(r % 2 == 0 and r < RATED for r in page["related"])
    assert page["different"] and all(r % 2 == 1 and r < RATED for r in page["different"])
    assert page["new_titles"] and all(r % 2 == 0 and r >= RATED for r in page["new_titles"])
