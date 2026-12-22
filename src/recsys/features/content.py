"""Build one content vector per title from three hand-made or curated blocks.

Blocks:
- style:  the 8 manual scores (0-3) from `style_scores.csv`
- genres: IMDb genres as multi-hot (0/1)
- character: characters, mantles and teams from `characters.json`, weighted by how big the
  role is in each title (lead > major > supporting > cameo), so Avengers films land close

Each block is scaled to unit length per title before the blocks are joined, so a block with
more columns (genres, characters) does not outweigh the style scores. Block weights then set
how much each block counts.
"""

import json
from pathlib import Path

import numpy as np
import pandas as pd

STYLE_FEATURES = ["action", "humor", "drama", "dark_tone", "cosmic", "stakes", "team", "mystic"]
MAX_STYLE_SCORE = 3


def load_style_scores(path: Path, imdb_ids: pd.Index) -> pd.DataFrame:
    """Read the style scores, one row per title, indexed by imdb_id.

    Fails if a catalog title is missing or a score is outside 0-3: a silent gap would give
    that title a zero vector and make it look unlike everything.
    """
    scores = pd.read_csv(path, dtype={"imdb_id": str}).set_index("imdb_id")[STYLE_FEATURES]
    missing = imdb_ids.difference(scores.index)
    if not missing.empty:
        raise ValueError(f"Style scores missing for: {missing.tolist()}")
    if not scores.isin(range(MAX_STYLE_SCORE + 1)).all().all():
        raise ValueError(f"Style scores must be whole numbers from 0 to {MAX_STYLE_SCORE}")
    return scores.loc[imdb_ids]


def load_character_weights(
    path: Path,
    imdb_ids: pd.Index,
    role_weights: dict[str, float],
    kind_weights: dict[str, float],
) -> pd.DataFrame:
    """Read characters.json as a table: one row per title, one column per entry.

    A cell is role weight x kind weight: Thor as lead (1.0) of kind character (1.0) = 1.0;
    Thanos as major (0.7) of kind villain (0.5) = 0.35. A cell is 0 where the entry does not
    appear. A kind with weight 0 is switched off: its entries stay in the file (the app uses
    them for explanations) but become no column. Every kind in the file must have a weight.
    """
    all_entries = json.loads(path.read_text())["characters"]
    unknown_kinds = {entry["kind"] for entry in all_entries} - set(kind_weights)
    if unknown_kinds:
        raise ValueError(f"No kind weight for: {sorted(unknown_kinds)}")
    characters = [entry for entry in all_entries if kind_weights[entry["kind"]] > 0]
    names = [character["name"] for character in characters]
    weights = pd.DataFrame(0.0, index=imdb_ids, columns=names)
    for character in characters:
        for appearance in character["titles"]:
            if appearance["imdb_id"] not in imdb_ids:
                raise ValueError(
                    f"{character['name']} lists a title not in the catalog: {appearance['imdb_id']}"
                )
            if appearance["role"] not in role_weights:
                raise ValueError(f"Unknown role {appearance['role']!r} for {character['name']}")
            weights.loc[appearance["imdb_id"], character["name"]] = (
                role_weights[appearance["role"]] * kind_weights[character["kind"]]
            )
    return weights


def genres_multi_hot(genres: pd.Series) -> pd.DataFrame:
    """Turn 'Action,Adventure' strings (indexed by imdb_id) into a 0/1 table."""
    return genres.str.get_dummies(sep=",")


def build_item_vectors(
    style: pd.DataFrame,
    genres: pd.DataFrame,
    characters: pd.DataFrame,
    block_weights: dict[str, float],
    min_titles: dict[str, int] | None = None,
) -> pd.DataFrame:
    """Join the blocks into one vector per title (rows indexed by imdb_id).

    Style scores are centered on the catalog mean first, so cosine similarity compares the
    shape of a title's style (funnier and less dark than average) and not just "has scores".

    `min_titles` (per tag block: genre, character) drops tag columns held by fewer titles
    than the minimum; blocks not listed keep every column. Effect on cosine: a column only one
    title holds adds nothing to any dot product (no other title shares it) but adds to that
    title's length, and each block is scaled to unit length, so its other columns shrink.
    A title with one shared and one unshared tag, both 1.0, has cosine 1/sqrt(2) = 0.71 with a
    title holding only the shared tag; dropping the unshared tag makes it 1.0. That can be
    wrong: if the unshared tag is the title's lead (She-Hulk), dropping it makes the title look
    like whatever its minor characters appear in. So the rule is opt-in per block, set in
    configs/content.yaml. Style is refused: it holds scores every title has, not tags.
    """
    min_titles = min_titles or {}
    if "style" in min_titles:
        raise ValueError("min_titles applies to tag blocks (genre, character), not style")
    blocks = {
        "style": style - style.mean(),
        "genre": genres,
        "character": characters,
    }
    weighted_blocks = []
    for name, block in blocks.items():
        block = _drop_constant_columns(block)
        if name in min_titles:
            block = _drop_rare_columns(block, min_titles[name])
        unit_block = _scale_rows_to_unit_length(block)
        # sqrt: the block's share of the dot product between two titles is then the weight.
        weighted_blocks.append(unit_block.add_prefix(f"{name}:") * np.sqrt(block_weights[name]))
    return pd.concat(weighted_blocks, axis=1)


def zero_vector_titles(vectors: pd.DataFrame) -> list[str]:
    """Ids of titles whose whole content vector is zero.

    A zero vector has cosine 0 with every title, so content can never recommend it by
    similarity and liking it adds nothing to a user profile. It happens silently when every
    tag a title holds belongs to a switched-off block or kind (2026-12-21: Guardians and
    Fantastic Four were tagged only by a team, and teams have weight 0).
    """
    is_zero = (vectors.to_numpy(dtype=float) == 0).all(axis=1)
    return vectors.index[is_zero].tolist()


def cosine_similarity_matrix(vectors: pd.DataFrame) -> pd.DataFrame:
    """Cosine similarity between every pair of rows, as a square table."""
    unit_vectors = _scale_rows_to_unit_length(vectors)
    return unit_vectors @ unit_vectors.T


def _drop_constant_columns(block: pd.DataFrame) -> pd.DataFrame:
    # A column every title shares (every title is tagged Action) makes everything look alike.
    return block.loc[:, block.nunique() > 1]


def _drop_rare_columns(block: pd.DataFrame, min_titles: int) -> pd.DataFrame:
    # Number of titles holding each tag (its document frequency).
    return block.loc[:, (block != 0).sum() >= min_titles]


def _scale_rows_to_unit_length(block: pd.DataFrame) -> pd.DataFrame:
    # Rows of zeros (a title with no character) stay zero instead of dividing by zero.
    lengths = np.linalg.norm(block.to_numpy(dtype=float), axis=1, keepdims=True)
    return block / np.where(lengths == 0, 1, lengths)


def build_content_vectors_from_files(
    catalog: pd.DataFrame, resources_dir: Path, config: dict
) -> pd.DataFrame:
    """Load the hand-made files and build the vectors for every catalog title.

    `config` is configs/content.yaml: block_weights, role_weights, kind_weights, min_titles.
    """
    imdb_ids = pd.Index(catalog["imdb_id"], name="imdb_id")
    style = load_style_scores(resources_dir / "style_scores.csv", imdb_ids)
    characters = load_character_weights(
        resources_dir / "characters.json",
        imdb_ids,
        config["role_weights"],
        config["kind_weights"],
    )
    genres = genres_multi_hot(catalog.set_index("imdb_id")["imdb_genres"]).loc[imdb_ids]
    return build_item_vectors(
        style, genres, characters, config["block_weights"], config["min_titles"]
    )
