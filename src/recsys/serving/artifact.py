"""The model artifact: everything the server needs, and nothing about any user.

One folder with two files:

- `manifest.json`: readable description (versions, training cutoff, dataset, feature schema,
  model configuration, calibration, titles in row order).
- `arrays.npz`: the numbers. With T titles, R of them with training ratings, k factors and
  F content features:

    item_factors   (R, k)   q_i of the matrix factorization
    mf_item_bias   (R,)     b_i of the matrix factorization
    baseline_bias  (R,)     b_i of the bias baseline (a different model, different values)
    content        (T, F)   unit-length content vectors
    item_counts    (R,)     training ratings per title

Row order: the R rated titles come first, so row r means the same title in every array.

`load_artifact` refuses a folder it cannot trust: another schema version, arrays that do not
match the checksum in the manifest, wrong shapes, or non-finite numbers.
"""

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np

SCHEMA_VERSION = 1  # raise it whenever the meaning or layout of either file changes
MANIFEST_NAME = "manifest.json"
ARRAYS_NAME = "arrays.npz"
ARRAY_NAMES = ("item_factors", "mf_item_bias", "baseline_bias", "content", "item_counts")


class ArtifactError(ValueError):
    """The artifact is missing, damaged, or not one this code can serve."""


@dataclass(frozen=True)
class ModelArtifact:
    manifest: dict
    item_factors: np.ndarray
    mf_item_bias: np.ndarray
    baseline_bias: np.ndarray
    content: np.ndarray
    item_counts: np.ndarray

    @property
    def title_ids(self) -> list[str]:
        """IMDb id of every row."""
        return [title["imdb_id"] for title in self.manifest["titles"]]

    @property
    def num_rated(self) -> int:
        return len(self.item_counts)

    def arrays(self) -> dict[str, np.ndarray]:
        return {name: getattr(self, name) for name in ARRAY_NAMES}


def save_artifact(artifact: ModelArtifact, folder: Path) -> dict:
    """Write both files and return the final manifest (with checksum and model version).

    The manifest is written last: if the export stops halfway, the old manifest no longer
    matches the new arrays and loading fails instead of mixing two models.
    """
    _validate(artifact)
    folder.mkdir(parents=True, exist_ok=True)
    arrays_path = folder / ARRAYS_NAME
    np.savez(arrays_path, **artifact.arrays())
    checksum = _sha256(arrays_path)
    manifest = artifact.manifest | {
        "schema_version": SCHEMA_VERSION,
        "arrays": {
            "file": ARRAYS_NAME,
            "sha256": checksum,
            "shapes": {name: list(a.shape) for name, a in artifact.arrays().items()},
            "dtype": "float64",
        },
    }
    manifest["model_version"] = model_version(manifest)
    (folder / MANIFEST_NAME).write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
    return manifest


def load_artifact(folder: Path) -> ModelArtifact:
    folder = Path(folder)
    try:
        manifest = json.loads((folder / MANIFEST_NAME).read_text())
    except (OSError, json.JSONDecodeError) as error:
        raise ArtifactError(f"Cannot read {folder / MANIFEST_NAME}: {error}") from error
    if manifest.get("schema_version") != SCHEMA_VERSION:
        raise ArtifactError(
            f"Artifact schema {manifest.get('schema_version')}, this code reads {SCHEMA_VERSION}"
        )
    arrays_path = folder / ARRAYS_NAME
    if not arrays_path.exists() or _sha256(arrays_path) != manifest["arrays"]["sha256"]:
        raise ArtifactError(f"{arrays_path} is missing or does not match its manifest")
    if model_version(manifest) != manifest["model_version"]:
        raise ArtifactError("The manifest was edited after export; export the model again")
    with np.load(arrays_path, allow_pickle=False) as stored:  # pickle could run code
        artifact = ModelArtifact(manifest, **{name: stored[name] for name in ARRAY_NAMES})
    _validate(artifact)
    return artifact


def model_version(manifest: dict) -> str:
    """Training cutoff + a hash of everything that can change a recommendation.

    Two exports with the same numbers and settings get the same version, whenever they ran.
    """
    decides = [
        manifest["arrays"]["sha256"],
        *(manifest[part] for part in ("model", "calibration", "titles", "feature_schema")),
    ]
    digest = hashlib.sha256(json.dumps(decides, sort_keys=True).encode()).hexdigest()
    return f"{manifest['training']['cutoff']}-{digest[:10]}"


def _validate(artifact: ModelArtifact) -> None:
    titles, rated = len(artifact.title_ids), artifact.num_rated
    factors = artifact.manifest["model"]["mf"]["n_factors"]
    features = len(artifact.manifest["feature_schema"]["content_features"])
    expected = {
        "item_factors": (rated, factors),
        "mf_item_bias": (rated,),
        "baseline_bias": (rated,),
        "content": (titles, features),
        "item_counts": (rated,),
    }
    for name, array in artifact.arrays().items():
        if array.shape != expected[name]:
            raise ArtifactError(f"{name} has shape {array.shape}, expected {expected[name]}")
        if array.dtype != np.float64 or not np.isfinite(array).all():
            raise ArtifactError(f"{name} must hold finite float64 numbers")
    if rated == 0 or rated > titles or (artifact.item_counts <= 0).any():
        raise ArtifactError("Rated titles must come first and have at least one rating")
    if len(set(artifact.title_ids)) != titles:
        raise ArtifactError("Duplicate title ids")


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()
