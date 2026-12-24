"""Speed of the API over real HTTP, and a check of the pages it returns.

    uv run python scripts/benchmark_api.py   # 25 s; writes reports/reference/api.json

Starts `uvicorn` with one worker and one math thread on this computer, and sends requests from
this process over a kept-open connection. The visitors are the simulated ones of
scripts/evaluate_picks.py (their picks only; nothing is scored against their later ratings).

- latency: time from sending a request to having read the whole answer; one client at a time,
  then several at once. No network and no proxy in between: a deployed server adds both.
- parity: every rated title must have the rank and score that the inference module gives it.
- shelves: how often each shelf and each hero rule appears.
"""

import argparse
import json
import os
import platform
import socket
import subprocess
import sys
import threading
import time
from collections import Counter
from http.client import HTTPConnection

import numpy as np
from evaluate_picks import make_picks_data

from recsys.api.app import PREFIX, Settings
from recsys.pipeline import REPO_ROOT
from recsys.serving.artifact import load_artifact
from recsys.serving.scorer import HybridScorer

OUTPUT = REPO_ROOT / "reports" / "reference" / "api.json"
WARM_UP = 200
START_LIMIT = 30  # seconds
JSON = {"Content-Type": "application/json"}
PICKS_PATH = f"{PREFIX}/recommendations/from-picks"


def start_server(port: int) -> tuple[subprocess.Popen, float]:
    """(process, seconds until /health answered)."""
    threads = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "VECLIB_MAXIMUM_THREADS")
    command = [sys.executable, "-m", "uvicorn", "recsys.api.app:app"]
    command += ["--port", str(port), "--no-access-log", "--log-level", "warning"]
    start = time.perf_counter()
    server = subprocess.Popen(command, env=os.environ | dict.fromkeys(threads, "1"))
    while time.perf_counter() - start < START_LIMIT:
        if server.poll() is not None:
            raise RuntimeError(f"The server stopped with code {server.returncode}")
        try:
            call(HTTPConnection("127.0.0.1", port, timeout=5), "GET", "/health")
            return server, time.perf_counter() - start
        except ConnectionError:
            time.sleep(0.02)
    server.terminate()
    raise RuntimeError("The server did not start in time")


def call(connection: HTTPConnection, method: str, path: str, body: bytes | None = None) -> bytes:
    connection.request(method, path, body, JSON if body else {})
    response = connection.getresponse()
    content = response.read()
    if response.status != 200:
        raise RuntimeError(f"{method} {path}: {response.status} {content[:300]!r}")
    return content


def measure(port: int, method: str, path: str, bodies: list[bytes | None], clients: int) -> dict:
    """Latency percentiles in ms when `clients` connections share the requests."""
    times: list[list[float]] = [[] for _ in range(clients)]
    failures: list[Exception] = []

    def client(number: int) -> None:
        try:
            connection = HTTPConnection("127.0.0.1", port, timeout=10)
            for body in bodies[number::clients]:
                start = time.perf_counter_ns()
                call(connection, method, path, body)
                times[number].append((time.perf_counter_ns() - start) / 1e6)
        except Exception as error:  # a thread cannot raise into the main one
            failures.append(error)

    workers = [threading.Thread(target=client, args=(n,)) for n in range(clients)]
    start = time.perf_counter()
    for worker in workers:
        worker.start()
    for worker in workers:
        worker.join()
    seconds = time.perf_counter() - start
    if failures:
        raise failures[0]
    p50, p95, p99 = np.percentile(np.concatenate(times), [50, 95, 99])
    return {
        "clients": clients, "requests": len(bodies), "p50_ms": float(p50), "p95_ms": float(p95),
        "p99_ms": float(p99), "requests_per_second": len(bodies) / seconds,
    }  # fmt: skip


def check_page(page: dict, picks: list[str], scorer: HybridScorer) -> None:
    ranked = scorer.recommend(picks, k=1000).ranked
    items = [page["hero"], *(item for s in page["sections"] for item in s["items"])]
    shown = [item["film"]["id"] for item in items]
    assert len(shown) == len(set(shown)) and not set(shown) & set(picks), picks
    for item in items:
        if item["hybridRank"] is not None:
            expected = ranked[item["hybridRank"] - 1]
            assert item["film"]["id"] == expected.title_id, picks
            assert item["score"]["value"] == expected.score, picks  # JSON keeps every digit


def summarize_pages(pages: list[dict]) -> dict:
    count = len(pages)
    shelves, sizes = Counter(), Counter()
    for page in pages:
        for section in page["sections"]:
            shelves[section["id"]] += 1
            sizes[section["id"]] += len(section["items"])
    return {
        "visitors": count,
        "shelf_shown": {name: n / count for name, n in shelves.items()},
        "mean_titles_when_shown": {name: sizes[name] / n for name, n in shelves.items()},
        "hero": {name: n / count for name, n in Counter(p["heroStrategy"] for p in pages).items()},
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--requests", type=int, default=5000, help="per measurement")
    args = parser.parse_args()

    artifact = load_artifact(Settings().artifact_dir)
    scorer = HybridScorer(artifact)
    imdb = {t["movie_id"]: t["imdb_id"] for t in artifact.manifest["titles"]}
    data = make_picks_data()
    # The table also holds the real training users: take only the simulated visitors.
    films = data.table.groupby("user_id")["movie_id"].agg(list)
    visitors = {
        n: [[imdb[m] for m in films[data.pseudo_ids[user, n]]] for user in data.users]
        for n in (1, 3, 5)
    }

    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        port = free.getsockname()[1]
    server, start_seconds = start_server(port)
    try:
        connection = HTTPConnection("127.0.0.1", port, timeout=10)
        shelves = {}
        for num_picks, everyone in visitors.items():
            pages = []
            for picks in everyone:
                assert len(picks) == num_picks
                body = json.dumps({"picks": picks}).encode()
                pages.append(json.loads(call(connection, "POST", PICKS_PATH, body)))
                check_page(pages[-1], picks, scorer)
            shelves[f"{num_picks}_picks"] = summarize_pages(pages)
        size = len(call(connection, "POST", PICKS_PATH, body))
        print("Parity holds for every page", flush=True)

        def bodies(num_picks: int) -> list[bytes]:
            everyone = visitors[num_picks]
            chosen = [everyone[i % len(everyone)] for i in range(args.requests)]
            return [json.dumps({"picks": picks}).encode() for picks in chosen]

        measure(port, "POST", PICKS_PATH, bodies(3)[:WARM_UP], 1)
        gets = [None] * args.requests
        latency = {
            "from_picks_3": measure(port, "POST", PICKS_PATH, bodies(3), 1),
            "from_picks_5": measure(port, "POST", PICKS_PATH, bodies(5), 1),
            "from_picks_3_8_clients": measure(port, "POST", PICKS_PATH, bodies(3), 8),
            "search": measure(port, "GET", f"{PREFIX}/movies/search?q=spider", gets, 1),
            "catalog": measure(port, "GET", f"{PREFIX}/catalog", gets, 1),
            "heroes": measure(port, "GET", f"{PREFIX}/heroes", gets, 1),
            "health": measure(port, "GET", "/health", gets, 1),
        }
        rss = subprocess.check_output(["ps", "-o", "rss=", "-p", str(server.pid)], text=True)
    finally:
        server.terminate()
        server.wait(timeout=10)
    result = {
        "note": "One uvicorn worker, client on the same computer. Test set not used.",
        "model_version": artifact.manifest["model_version"],
        "machine": f"{platform.system()} {platform.machine()}, 1 math thread",
        "python": platform.python_version(),
        "start_to_healthy_seconds": start_seconds,
        "server_memory_mb": int(rss) / 1024,
        "recommendation_response_kb": size / 1024,
        "latency": latency,
        "pages_match_the_scorer": True,
        "shelves": shelves,
    }
    OUTPUT.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
