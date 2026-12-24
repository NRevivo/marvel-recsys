"""The folder uploaded to Vercel, built from the small world of serving_world.py."""

import importlib.util
import json
import re
import subprocess
import sys

import pytest
from serving_world import title_id, write_files

from recsys.api.app import Settings
from recsys.pipeline import REPO_ROOT


@pytest.fixture(scope="module")
def script():
    spec = importlib.util.spec_from_file_location(
        "build_deploy", REPO_ROOT / "scripts" / "build_deploy.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def server(script, tmp_path_factory):
    folder = tmp_path_factory.mktemp("deploy") / "server"
    script.copy_server(folder, Settings(**write_files(tmp_path_factory.mktemp("world"))))
    return folder


def run_server(folder):
    """Start main.py the way the host does: from its own folder, with only that code."""
    code = """
import sys
import main, recsys
from fastapi.testclient import TestClient
with TestClient(main.app) as client:
    titles = client.get("/api/v1/catalog").json()["items"]
    picks = {"picks": [titles[0]["id"]]}
    status = client.post("/api/v1/recommendations/from-picks", json=picks).status_code
print(recsys.__file__, len(titles), status, "torch" in sys.modules, "pandas" in sys.modules)
"""
    # -B: no saved bytecode. A test edits main.py between two starts, and Python would not notice a
    # change of the same length within the same second.
    command = [sys.executable, "-B", "-c", code]
    return subprocess.run(command, cwd=folder, capture_output=True, text=True, timeout=60)


def test_the_server_folder_runs_alone(script, server):
    refused = run_server(server)
    assert refused.returncode != 0
    assert f"Expected model {script.model_version()}" in refused.stderr

    main = server / "main.py"
    version = json.loads((server / "model" / "manifest.json").read_text())["model_version"]
    main.write_text(main.read_text().replace(script.model_version(), version))
    started = run_server(server)
    assert started.returncode == 0, started.stderr
    module, titles, *rest = started.stdout.split()
    assert module == str((server / "recsys" / "__init__.py").resolve())
    assert int(titles) > 0
    assert rest == ["200", "False", "False"]


def test_the_server_folder_has_no_training_code(server):
    assert sorted(p.name for p in (server / "recsys").iterdir() if p.name != "__pycache__") == [
        "__init__.py", "api", "serving",
    ]  # fmt: skip


def test_the_requirements_are_the_locked_server_packages(script, tmp_path):
    script.write_requirements(tmp_path / "requirements.txt")
    text = (tmp_path / "requirements.txt").read_text()
    names = set(re.findall(r"^([\w.-]+)==", text, flags=re.M))
    assert {"fastapi", "numpy"} <= names
    assert not names & {"torch", "pandas", "scipy", "pytest", "recsys"}


def test_only_the_images_of_the_catalog_are_copied(script, tmp_path):
    source = tmp_path / "images" / "posters"
    source.mkdir(parents=True)
    for name in ("shown.jpg", "other.jpg"):
        (source / name).write_bytes(b"image")
    script.copy_images(tmp_path / "web", {"/artwork/posters/shown.jpg"}, tmp_path / "images")
    copied = [p.name for p in (tmp_path / "web").rglob("*.jpg")]
    assert copied == ["shown.jpg"]


@pytest.mark.parametrize("name", [".env", "marvel_ratings.parquet", "ratings.csv"])
def test_an_unexpected_file_stops_the_build(script, tmp_path, name):
    (tmp_path / "web").mkdir()
    (tmp_path / "web" / "index.html").write_text("page")
    assert script.check(tmp_path)[0] == 1
    (tmp_path / "web" / name).write_text("private")
    with pytest.raises(SystemExit, match="Not expected"):
        script.check(tmp_path)


def test_a_folder_too_big_for_the_free_plan_stops_the_build(script, tmp_path, monkeypatch):
    monkeypatch.setattr(script, "MAX_MEGABYTES", 0.001)
    (tmp_path / "web").mkdir()
    (tmp_path / "web" / "share.png").write_bytes(bytes(2_000))
    with pytest.raises(SystemExit, match="more than"):
        script.check(tmp_path)


def test_the_container_and_vercel_run_the_same_model(script):
    dockerfile = (REPO_ROOT / "Dockerfile").read_text()
    assert f"ARG MODEL_VERSION={script.model_version()}\n" in dockerfile


def test_every_address_reaches_the_right_service():
    config = json.loads((REPO_ROOT / "deploy" / "vercel.json").read_text())

    def service(path):
        return next(
            rule["destination"]["service"]
            for rule in config["rewrites"]
            if re.fullmatch(rule["source"], path)
        )

    assert service("/api/v1/recommendations/from-picks") == "api"
    assert service(f"/title/{title_id(1)}") == service("/artwork/posters/x.jpg") == "web"

    # Pages of the app get index.html; a missing image or script stays a 404.
    (fallback,) = config["services"]["web"]["rewrites"]
    for page in ("/", "/explore", "/library/watchlist", f"/title/{title_id(1)}"):
        assert re.fullmatch(fallback["source"], page)
    for file in ("/artwork/posters/x.jpg", "/assets/index-old.js"):
        assert not re.fullmatch(fallback["source"], file)
