import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import yaml

from recsys.features.content import (
    STYLE_FEATURES,
    build_item_vectors,
    cosine_similarity_matrix,
    genres_multi_hot,
    load_character_weights,
    load_style_scores,
    zero_vector_titles,
)

IDS = pd.Index(["tt1", "tt2", "tt3"], name="imdb_id")
WEIGHTS = {"style": 1.0, "genre": 1.0, "character": 1.0}
ROLES = {"lead": 1.0, "cameo": 0.1}
KINDS = {"character": 1.0, "villain": 0.0}


def make_style(rows: list[list[int]]) -> pd.DataFrame:
    return pd.DataFrame(rows, index=IDS, columns=STYLE_FEATURES)


def test_style_scores_must_cover_the_catalog(tmp_path):
    path = tmp_path / "style.csv"
    path.write_text("imdb_id," + ",".join(STYLE_FEATURES) + "\ntt1,1,1,1,1,1,1,1,1\n")
    with pytest.raises(ValueError, match="missing"):
        load_style_scores(path, IDS)


def test_style_scores_outside_0_to_3_are_rejected(tmp_path):
    path = tmp_path / "style.csv"
    rows = "".join(f"{i},1,1,1,1,1,1,1,4\n" for i in IDS)
    path.write_text("imdb_id," + ",".join(STYLE_FEATURES) + "\n" + rows)
    with pytest.raises(ValueError, match="0 to 3"):
        load_style_scores(path, IDS)


def write_characters(tmp_path, entries: list[dict]):
    path = tmp_path / "characters.json"
    path.write_text(json.dumps({"characters": entries}))
    return path


def thor(titles: list[dict]) -> dict:
    return {"name": "Thor", "kind": "character", "titles": titles}


def thanos(titles: list[dict]) -> dict:
    return {"name": "Thanos", "kind": "villain", "titles": titles}


def test_character_cells_hold_the_role_weight(tmp_path):
    path = write_characters(
        tmp_path,
        [thor([{"imdb_id": "tt1", "role": "lead"}, {"imdb_id": "tt3", "role": "cameo"}])],
    )
    assert load_character_weights(path, IDS, ROLES, KINDS)["Thor"].tolist() == [1.0, 0.0, 0.1]


def test_cell_is_role_weight_times_kind_weight(tmp_path):
    path = write_characters(tmp_path, [thanos([{"imdb_id": "tt2", "role": "cameo"}])])
    weights = load_character_weights(path, IDS, ROLES, {"villain": 0.5})
    assert weights["Thanos"].tolist() == pytest.approx([0.0, 0.05, 0.0])


def test_kind_with_weight_0_is_switched_off(tmp_path):
    # The villain stays in the file but becomes no column.
    path = write_characters(
        tmp_path,
        [thor([{"imdb_id": "tt1", "role": "lead"}]), thanos([{"imdb_id": "tt1", "role": "lead"}])],
    )
    weights = load_character_weights(path, IDS, ROLES, KINDS)
    assert weights.columns.tolist() == ["Thor"]


def test_kind_without_a_weight_is_rejected(tmp_path):
    # A typo or a new kind must not silently vanish from the vectors.
    path = write_characters(tmp_path, [thanos([{"imdb_id": "tt1", "role": "lead"}])])
    with pytest.raises(ValueError, match="No kind weight"):
        load_character_weights(path, IDS, ROLES, {"character": 1.0})


def test_unknown_role_is_rejected(tmp_path):
    path = write_characters(tmp_path, [thor([{"imdb_id": "tt1", "role": "star"}])])
    with pytest.raises(ValueError, match="Unknown role"):
        load_character_weights(path, IDS, ROLES, KINDS)


def one_title_tag_inputs():
    # Moon Knight is in tt1 only: it links nothing, but it makes tt1's vector longer.
    style = make_style([[1] * 8, [1] * 8, [1] * 8])
    genres = pd.DataFrame({"Action": [1, 1, 1]}, index=IDS)
    characters = pd.DataFrame({"Thor": [1.0, 1.0, 0.0], "Moon Knight": [1.0, 0.0, 0.0]}, index=IDS)
    return style, genres, characters


def test_min_titles_2_drops_a_one_title_character():
    vectors = build_item_vectors(*one_title_tag_inputs(), WEIGHTS, {"character": 2})

    assert "character:Moon Knight" not in vectors.columns
    assert cosine_similarity_matrix(vectors).loc["tt1", "tt2"] == pytest.approx(1.0)


def test_blocks_without_min_titles_keep_every_column():
    # The rule is opt-in per block: without it, the one-title column stays and costs
    # tt1 cosine 1/sqrt(2) with tt2 in the character block.
    vectors = build_item_vectors(*one_title_tag_inputs(), {**WEIGHTS, "genre": 0, "style": 0})

    assert "character:Moon Knight" in vectors.columns
    assert cosine_similarity_matrix(vectors).loc["tt1", "tt2"] == pytest.approx(1 / np.sqrt(2))


def test_min_titles_is_applied_per_block():
    style, _, characters = one_title_tag_inputs()
    genres = pd.DataFrame({"Action": [1, 1, 0], "Musical": [1, 0, 0]}, index=IDS)

    vectors = build_item_vectors(style, genres, characters, WEIGHTS, {"character": 2})

    assert "character:Moon Knight" not in vectors.columns
    assert "genre:Musical" in vectors.columns


def test_min_titles_is_refused_for_style():
    with pytest.raises(ValueError, match="not style"):
        build_item_vectors(*one_title_tag_inputs(), WEIGHTS, {"style": 2})


def test_genres_split_on_commas():
    genres = pd.Series(["Action,Comedy", "Action", "Action,Drama"], index=IDS)
    table = genres_multi_hot(genres)
    assert table.loc["tt1"].to_dict() == {"Action": 1, "Comedy": 1, "Drama": 0}


def test_column_shared_by_every_title_is_dropped():
    style = make_style(
        [[3, 0, 0, 0, 0, 0, 0, 0], [0, 3, 0, 0, 0, 0, 0, 0], [3, 0, 0, 0, 0, 0, 0, 0]]
    )
    genres = pd.DataFrame({"Action": [1, 1, 1], "Comedy": [0, 1, 1]}, index=IDS)
    characters = pd.DataFrame({"Thor": [1, 0, 0]}, index=IDS)

    vectors = build_item_vectors(style, genres, characters, WEIGHTS)

    assert "genre:Action" not in vectors.columns
    assert "genre:Comedy" in vectors.columns


def test_each_block_counts_by_its_weight():
    # Two titles share their character but differ in everything else.
    style = make_style(
        [[3, 0, 0, 0, 0, 0, 0, 0], [0, 3, 0, 0, 0, 0, 0, 0], [0, 0, 3, 0, 0, 0, 0, 0]]
    )
    genres = pd.DataFrame({"Comedy": [1, 0, 0], "Drama": [0, 1, 1]}, index=IDS)
    characters = pd.DataFrame({"Thor": [1, 1, 0]}, index=IDS)

    low = cosine_similarity_matrix(
        build_item_vectors(style, genres, characters, {**WEIGHTS, "character": 0.1})
    )
    high = cosine_similarity_matrix(
        build_item_vectors(style, genres, characters, {**WEIGHTS, "character": 10})
    )

    assert high.loc["tt1", "tt2"] > low.loc["tt1", "tt2"]


def test_identical_titles_have_similarity_1():
    style = make_style(
        [[3, 1, 0, 0, 0, 0, 0, 0], [3, 1, 0, 0, 0, 0, 0, 0], [0, 0, 3, 3, 0, 0, 0, 0]]
    )
    genres = pd.DataFrame({"Comedy": [1, 1, 0]}, index=IDS)
    characters = pd.DataFrame({"Thor": [1, 1, 0]}, index=IDS)

    similarity = cosine_similarity_matrix(build_item_vectors(style, genres, characters, WEIGHTS))

    assert similarity.loc["tt1", "tt2"] == pytest.approx(1.0)
    assert np.allclose(np.diag(similarity), 1.0)


def test_zero_vector_titles_lists_all_zero_rows():
    vectors = pd.DataFrame([[0.0, 0.0], [0.0, 0.5], [0.0, 0.0]], index=IDS)
    assert zero_vector_titles(vectors) == ["tt1", "tt3"]


REPO_ROOT = Path(__file__).resolve().parents[1]


def test_curated_metadata_gives_every_title_a_content_vector():
    """Regression check on the real files: with the weights in configs/content.yaml, no
    catalog title may end up with an all-zero content vector (it would be unreachable)."""
    resources = REPO_ROOT / "resources" / "marvel"
    config = yaml.safe_load((REPO_ROOT / "configs" / "content.yaml").read_text())
    imdb_ids = pd.Index(
        pd.read_csv(resources / "style_scores.csv", dtype={"imdb_id": str})["imdb_id"],
        name="imdb_id",
    )
    style = load_style_scores(resources / "style_scores.csv", imdb_ids)
    characters = load_character_weights(
        resources / "characters.json", imdb_ids, config["role_weights"], config["kind_weights"]
    )
    # Genres come from IMDb (data/, not in git); give every title one shared genre, which is
    # dropped as constant, so the check covers only the committed blocks.
    genres = pd.DataFrame({"Action": 1}, index=imdb_ids)
    vectors = build_item_vectors(
        style, genres, characters, config["block_weights"], config["min_titles"]
    )
    assert zero_vector_titles(vectors) == []
