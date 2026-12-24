"""Speed, size and memory of the inference module, without a web server.

    uv run python scripts/benchmark_serving.py

Every start is a fresh Python process with one thread and only NumPy, like a small server.
- latency: one `recommend` call, per scenario, after a warm-up; P50 and P95.
- loading: reading and checking the artifact and building the scorer, in 20 fresh processes.
- memory: resident memory after each step.
The numbers belong to this computer. A small cloud machine will be slower.
"""

import argparse
import json
import os
import platform
import subprocess
import sys
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
STARTS = 20
REQUESTS = 5000  # per scenario
WARM_UP = 200
SCENARIOS = {  # scenario -> (rated picks, unrated picks)
    "no_picks": (0, 0),
    "rated_only": (5, 0),
    "unrated_only": (0, 5),
    "mixed": (3, 2),
    "rated_only_20_picks": (20, 0),
}


def memory_mb() -> float:
    command = ["ps", "-o", "rss=", "-p", str(os.getpid())]
    return int(subprocess.check_output(command, text=True)) / 1024


def child(folder: Path, requests: int) -> dict:
    """Runs in the fresh process: imports happen here so they can be measured."""
    memory = {"python": memory_mb()}
    start = time.perf_counter()
    import numpy as np

    numpy_seconds = time.perf_counter() - start
    memory["with_numpy"] = memory_mb()
    start = time.perf_counter()
    from recsys.serving.artifact import load_artifact
    from recsys.serving.scorer import HybridScorer

    scorer = HybridScorer(load_artifact(folder))
    load_seconds = time.perf_counter() - start
    memory["with_model"] = memory_mb()
    result = {
        "numpy_import_ms": 1000 * numpy_seconds,
        "model_load_ms": 1000 * load_seconds,
        "memory_mb": memory,
    }
    if requests:
        rng = np.random.default_rng(42)
        ids, rated = scorer.artifact.title_ids, scorer.artifact.num_rated
        result["latency_ms"] = {}
        for name, (num_rated, num_unrated) in SCENARIOS.items():
            times = []
            for _ in range(WARM_UP + requests):
                rows = [
                    *rng.choice(rated, num_rated, replace=False),
                    *(rated + rng.choice(len(ids) - rated, num_unrated, replace=False)),
                ]
                picks = [ids[row] for row in rows]
                start = time.perf_counter_ns()
                scorer.recommend(picks, k=10)
                times.append((time.perf_counter_ns() - start) / 1e6)
            p50, p95 = np.percentile(times[WARM_UP:], [50, 95])
            result["latency_ms"][name] = {"p50": float(p50), "p95": float(p95)}
        memory["after_requests"] = memory_mb()
    return result


def start_child(folder: Path, requests: int) -> dict:
    threads = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "VECLIB_MAXIMUM_THREADS")
    command = [sys.executable, __file__, str(folder), "--child", "--requests", str(requests)]
    environment = os.environ | dict.fromkeys(threads, "1")
    return json.loads(subprocess.check_output(command, text=True, env=environment))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument(
        "folder", nargs="?", type=Path, default=REPO_ROOT / "artifacts" / "hybrid-2022-07-01"
    )
    parser.add_argument("--requests", type=int, default=REQUESTS)
    parser.add_argument("--child", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.child:
        print(json.dumps(child(args.folder, args.requests)))
        return
    loads = [start_child(args.folder, 0) for _ in range(STARTS)]
    result = start_child(args.folder, args.requests)
    for key in ("numpy_import_ms", "model_load_ms"):
        values = sorted(run[key] for run in loads)
        result[key] = {"median": values[len(values) // 2], "max": values[-1]}
    result["artifact_kb"] = {
        path.name: path.stat().st_size / 1024 for path in sorted(args.folder.iterdir())
    }
    manifest = json.loads((args.folder / "manifest.json").read_text())
    result["model_version"] = manifest["model_version"]
    result["machine"] = f"{platform.system()} {platform.machine()}, 1 thread"
    result["python"] = platform.python_version()
    result["requests_per_scenario"] = args.requests
    out = REPO_ROOT / "data" / "reports" / "serving" / "benchmark.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
