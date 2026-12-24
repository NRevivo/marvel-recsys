"""A small hand-made model and catalog for the page and API tests: no data files, no training.

Rated films 0-11, titles without ratings 12-17. Character "Even" is in every even title, "Odd"
in every odd one, so what is related to a pick is known by looking at its number. Title 17 has
a character of its own and is related to nothing.
"""

import json
from pathlib import Path

import numpy as np

from recsys.pipeline import load_config
from recsys.serving.artifact import ModelArtifact, save_artifact

RATED, TITLES = 12, 18
CHARACTERS = ["Even", "Odd", "Even Friend", "Loner"]


def title_id(row: int) -> str:
    return f"tt{row:07d}"


def ids(*rows: int) -> list[str]:
    return [title_id(row) for row in rows]


def make_artifact() -> ModelArtifact:
    rng = np.random.default_rng(3)
    content = np.zeros((TITLES, 4))
    content[::2, 0] = 1.0
    content[1::2, 1] = 1.0
    content[[0, 2, 4, 14], 2] = rng.uniform(0.2, 0.9, 4)
    content[17] = [0, 0, 0, 1.0]
    manifest = {
        "model": {
            "name": "fixed_hybrid", "new_user_component": "bias", "cf_weight": 0.8,
            "pick_rating": 5.0,
            "mf": {"n_factors": 2, "factor_reg": 0.1, "bias_reg": 0.02, "global_mean": 3.5},
        },
        "calibration": load_config("hybrid")["calibration"],
        "training": {"cutoff": "2022-07-01", "num_rated_titles": RATED},
        "feature_schema": {"content_features": [f"character:{name}" for name in CHARACTERS]},
        "titles": [{"imdb_id": title_id(row), "rated": row < RATED} for row in range(TITLES)],
    }  # fmt: skip
    return ModelArtifact(
        manifest, rng.normal(size=(RATED, 2)), rng.normal(size=RATED), rng.normal(size=RATED),
        content / np.linalg.norm(content, axis=1, keepdims=True), np.ones(RATED),
    )  # fmt: skip


def write_files(folder: Path) -> dict[str, Path]:
    """The files a server needs, as Settings arguments."""
    save_artifact(make_artifact(), folder / "model")
    names = {0: "Spider-Man", 1: "The Amazing Spider-Man", 2: "Éternals", 12: "Spider-Noir"}
    films = [
        {
            "id": title_id(row), "imdbId": title_id(row),
            "kind": "film" if row < 15 else "series", "title": names.get(row, f"Title {row}"),
            "year": 2000 + row, "runtime": "2h", "genres": ["Action"], "tone": row / 20,
            "color": "#000000", "blurb": "", "posterUrl": f"/artwork/posters/{title_id(row)}.jpg",
            "backdropUrl": f"/artwork/backdrops/{title_id(row)}.jpg",
        }
        for row in range(TITLES)
    ]  # fmt: skip
    del films[3]["posterUrl"]  # a title without artwork
    for film in films:
        film |= {"cast": [], "related": {"basis": "style", "titleIds": ids(0, 1)}}
    films[2]["related"] = {"basis": "characters", "titleIds": ids(4, 0)}
    films[2]["cast"] = [
        {"name": "Even", "actor": "A", "characterId": "even",
         "portraitUrl": "/artwork/portraits/7.jpg"},
        {"name": "A Voice", "actor": "B", "characterId": None, "portraitUrl": None},
    ]  # fmt: skip
    characters = [
        {"name": "Even", "kind": "character", "titles": [
            {"imdb_id": title_id(0), "role": "lead"}, {"imdb_id": title_id(2), "role": "cameo"}]},
        {"name": "Odd", "kind": "mantle", "titles": [{"imdb_id": title_id(1), "role": "major"}]},
        {"name": "Bad One", "kind": "villain", "titles": [
            {"imdb_id": title_id(1), "role": "lead"}]},
    ]  # fmt: skip
    (folder / "catalog.json").write_text(json.dumps(films))
    (folder / "characters.json").write_text(json.dumps({"characters": characters}))
    posters = folder / "images" / "posters"
    posters.mkdir(parents=True)
    (posters / f"{title_id(0)}.jpg").write_bytes(b"jpeg")
    (folder / "images" / "portraits").mkdir()
    for person in (7, 8):
        (folder / "images" / "portraits" / f"{person}.jpg").write_bytes(b"face")
    (folder / "images" / "secret.txt").write_text("secret")
    return {
        "artifact_dir": folder / "model",
        "catalog_path": folder / "catalog.json",
        "characters_path": folder / "characters.json",
        "images_dir": folder / "images",
    }
