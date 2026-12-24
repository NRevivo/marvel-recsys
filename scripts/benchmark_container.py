"""Check and measure the Docker image of the API on this computer.

    docker compose build
    uv run python scripts/benchmark_container.py                      # about 1 minute
    uv run python scripts/benchmark_container.py --image NAME --check-only   # no measurements

The container gets what a small cloud machine has, one processor and 512 MB, a read-only disk
and no privileges.

- checks: who it runs as, what is inside, every page against the inference module, the health
  check, PORT, a clean stop, and that a wrong model stops the start.
- size: compressed layers (what is downloaded) and the unpacked files.
- startup: from `docker run` to the first answered /health, a new container each time.
- memory: of the container after loading, and the highest value after all requests.
- latency: the same requests and code as scripts/benchmark_api.py.
Writes reports/reference/container.json (not with --check-only).
"""

import argparse
import json
import subprocess
import tarfile
import time
import uuid
from contextlib import contextmanager
from http.client import HTTPConnection, HTTPException

from benchmark_api import (
    PICKS_PATH,
    WARM_UP,
    call,
    check_every_page,
    load_visitors,
    measure,
    request_bodies,
)

from recsys.api.app import PREFIX, Settings
from recsys.pipeline import REPO_ROOT
from recsys.serving.artifact import load_artifact
from recsys.serving.scorer import HybridScorer

OUTPUT = REPO_ROOT / "reports" / "reference" / "container.json"
LIMITS = ["--cpus", "1", "--memory", "512m", "--read-only", "--cap-drop", "ALL"]
LIMITS += ["--security-opt", "no-new-privileges:true"]
STARTS = 10
START_LIMIT = 60  # seconds
UNWANTED = ("torch", "pandas", "scipy", "polars", "duckdb", "pyarrow", "matplotlib", "pytest")


def docker(*arguments: str) -> str:
    done = subprocess.run(["docker", *arguments], capture_output=True, text=True, timeout=120)
    if done.returncode != 0:
        raise RuntimeError(f"docker {' '.join(arguments[:3])}: {done.stderr.strip()[-500:]}")
    return done.stdout.strip()


@contextmanager
def container(image: str, *options: str, inside_port: int = 8000):
    """(name, port, seconds to the first answer). Removed at the end, whatever happens."""
    name = f"recsys-check-{uuid.uuid4().hex[:8]}"
    publish = ["--publish", f"127.0.0.1::{inside_port}"]
    start = time.perf_counter()
    try:
        docker("run", "--detach", "--name", name, *publish, *LIMITS, *options, image)
        port = int(docker("port", name, f"{inside_port}/tcp").rsplit(":", 1)[1])
        while True:
            try:
                call(HTTPConnection("127.0.0.1", port, timeout=5), "GET", "/health")
                break
            except (OSError, HTTPException):
                if time.perf_counter() - start > START_LIMIT:
                    raise RuntimeError(f"No answer: {docker('logs', name)}") from None
                time.sleep(0.01)
        yield name, port, time.perf_counter() - start
    finally:
        subprocess.run(["docker", "rm", "--force", name], capture_output=True, timeout=60)


def memory_mb(name: str, file: str) -> float:
    return int(docker("exec", name, "cat", f"/sys/fs/cgroup/{file}")) / 1024**2


def check_inside(name: str) -> dict:
    code = (
        "import importlib.util as u, json, os, platform, importlib.metadata as m;"
        f"found = [n for n in {UNWANTED!r} if u.find_spec(n)];"
        "writable = [d for d in ('/app', '/app/model', '/app/src') if os.access(d, os.W_OK)];"
        "print(json.dumps({'uid': os.getuid(), 'machine': platform.machine(),"
        " 'python': platform.python_version(), 'unwanted_packages': found,"
        " 'writable_folders': writable, 'packages': len(list(m.distributions()))}))"
    )
    inside = json.loads(docker("exec", name, "python", "-c", code))
    if inside["uid"] == 0 or inside["unwanted_packages"] or inside["writable_folders"]:
        raise RuntimeError(f"The image is not as promised: {inside}")
    files = docker("exec", name, "find", "/app", "-path", "/app/.venv", "-prune", "-o",
                   "-type", "f", "-not", "-name", "*.pyc", "-print").splitlines()  # fmt: skip
    return inside | {"files": sorted(files)}


def wait_until_healthy(name: str) -> str:
    for _ in range(100):
        status = docker("inspect", "--format", "{{.State.Health.Status}}", name)
        if status != "starting":
            break
        time.sleep(0.2)
    if status != "healthy":
        raise RuntimeError(f"Docker's health check says {status}")
    return status


def check_stop(name: str) -> dict:
    start = time.perf_counter()
    docker("stop", name)
    seconds = time.perf_counter() - start
    code = int(docker("inspect", "--format", "{{.State.ExitCode}}", name))
    if code != 0:  # 137 would mean that it was killed after ignoring the signal
        raise RuntimeError(f"Exit code {code} after docker stop")
    return {"seconds": seconds, "exit_code": code}


def check_wrong_model(image: str) -> str:
    """The server must refuse to start, and say why."""
    options = ["--rm", *LIMITS, "--env", "RECSYS_MODEL_VERSION=another-model"]
    run = subprocess.run(
        ["docker", "run", *options, image], capture_output=True, text=True, timeout=60
    )
    message = "Expected model another-model"
    if run.returncode == 0 or message not in run.stdout + run.stderr:
        raise RuntimeError(f"A wrong model was accepted: {run.returncode} {run.stderr[-300:]}")
    return f"exit code {run.returncode}"


def image_size(image: str) -> dict:
    """Layers are read from the exported image, so the numbers do not depend on Docker's store."""
    export = subprocess.Popen(["docker", "save", image], stdout=subprocess.PIPE)
    compressed = 0
    with tarfile.open(fileobj=export.stdout, mode="r|") as archive:
        for member in archive:
            if member.name.startswith("blobs/") and member.size > 0:
                compressed += member.size
    export.wait()
    # A container of its own: the limited one may not read every system folder.
    options = ["--rm", "--user", "0", "--entrypoint", "du"]
    unpacked = docker("run", *options, image, "-skx", "/").split()[0]
    return {"download_mb": compressed / 1e6, "unpacked_mb": int(unpacked) * 1024 / 1e6}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--image", default="marvel-recsys-api")
    parser.add_argument("--requests", type=int, default=5000, help="per measurement")
    parser.add_argument("--check-only", action="store_true")
    args = parser.parse_args()

    scorer = HybridScorer(load_artifact(Settings().artifact_dir))
    visitors = load_visitors(scorer)
    result = {"note": "One processor, 512 MB, client on the same computer. Test set not used."}
    with container(args.image) as (name, port, _):
        loaded = memory_mb(name, "memory.current")
        result["inside"] = check_inside(name)
        result["health"] = wait_until_healthy(name)
        _, result["parity"] = check_every_page(port, visitors, scorer)
        if not args.check_only:
            result["image"] = image_size(args.image)
            three = request_bodies(visitors, 3, args.requests)
            gets = [None] * args.requests
            search = f"{PREFIX}/movies/search?q=spider"
            measure(port, "POST", PICKS_PATH, three[:WARM_UP], 1)
            result["latency"] = {
                "from_picks_3": measure(port, "POST", PICKS_PATH, three, 1),
                "from_picks_3_8_clients": measure(port, "POST", PICKS_PATH, three, 8),
                "search": measure(port, "GET", search, gets, 1),
                "health": measure(port, "GET", "/health", gets, 1),
            }
            result["memory_mb"] = {
                "after_loading": loaded,
                "after_requests": memory_mb(name, "memory.current"),
                "highest": memory_mb(name, "memory.peak"),
            }
        result["stop"] = check_stop(name)
    with container(args.image, "--env", "PORT=9090", inside_port=9090) as (name, _, _):
        result["port_from_environment"] = wait_until_healthy(name)
    result["wrong_model"] = check_wrong_model(args.image)
    if not args.check_only:
        seconds = []
        for _ in range(STARTS):
            with container(args.image) as (_, _, waited):
                seconds.append(waited)
        seconds.sort()
        result["startup_seconds"] = {
            "median": (seconds[STARTS // 2 - 1] + seconds[STARTS // 2]) / 2, "max": seconds[-1],
            "starts": STARTS,
        }  # fmt: skip
        OUTPUT.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
