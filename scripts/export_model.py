"""Train the fixed hybrid and write the artifact the server loads.

    uv run python scripts/export_model.py                       # production: up to the test set
    uv run python scripts/export_model.py --cutoff 2021-07-01   # validation cutoff, for parity

Writes artifacts/hybrid-<cutoff>/ (no user data) and, for scripts/check_serving_parity.py, the
fitted offline models to data/reports/serving/ (holds user vectors: local only, never shipped).
One ALS fit, about 3 minutes. A cutoff inside the test set is refused.
"""

import argparse
import pickle

from recsys.compute import ExperimentLock, run_jobs, write_atomically
from recsys.export import build_artifact, load_training_history
from recsys.pipeline import (
    LOCK_PATH,
    REPO_ROOT,
    film_vectors_by_movie_id,
    load_config,
    make_hybrid_components,
    title_vectors,
)
from recsys.serving.artifact import save_artifact

ARTIFACTS = REPO_ROOT / "artifacts"
FITTED = REPO_ROOT / "data" / "reports" / "serving"


def export(cutoff: str) -> str:
    history, catalog = load_training_history(cutoff)
    print(f"Training on {len(history):,} ratings before {cutoff}", flush=True)
    components = make_hybrid_components(
        film_vectors_by_movie_id(catalog), load_config("evaluation")["relevant_rating"]
    )
    components.fit(history)
    if not components.mf.converged:
        raise RuntimeError("ALS did not converge; not exporting")
    FITTED.mkdir(parents=True, exist_ok=True)
    write_atomically(
        FITTED / f"components_{cutoff}.pkl", lambda path: path.write_bytes(pickle.dumps(components))
    )
    artifact = build_artifact(components, history, catalog, title_vectors(catalog), cutoff)
    folder = ARTIFACTS / f"hybrid-{cutoff}"
    manifest = save_artifact(artifact, folder)
    return f"{manifest['model_version']} -> {folder.relative_to(REPO_ROOT)}"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--cutoff", default=load_config("evaluation")["test_start"])
    parser.add_argument("--timeout", type=float, default=15, help="minutes allowed")
    args = parser.parse_args()
    with ExperimentLock(LOCK_PATH):
        run_jobs({f"export {args.cutoff}": (export, (args.cutoff,))}, args.timeout)


if __name__ == "__main__":
    main()
