"""The API over HTTP, on the small world of serving_world.py, and on the real files if present."""

import json
import re
import socket
import subprocess
import sys
import tomllib
from dataclasses import replace

import pytest
from fastapi.testclient import TestClient
from serving_world import RATED, TITLES, ids, title_id, write_files

from recsys.api.app import Settings, create_app
from recsys.api.healthcheck import is_healthy
from recsys.pipeline import REPO_ROOT
from recsys.serving.artifact import load_artifact
from recsys.serving.scorer import HybridScorer

PICKS_URL = "/api/v1/recommendations/from-picks"


@pytest.fixture(scope="module")
def settings(tmp_path_factory):
    return Settings(**write_files(tmp_path_factory.mktemp("api")))


@pytest.fixture(scope="module")
def client(settings):
    with TestClient(create_app(settings)) as client:
        yield client


def post(client, **body):
    return client.post(PICKS_URL, json=body)


# ------------------------------------------------------------------------- recommendations
def test_recommendations_follow_the_scorer(client, settings):
    response = post(client, picks=ids(0, 1, 3), shelfSize=5)
    assert response.status_code == 200
    body = response.json()
    ranked = HybridScorer(load_artifact(settings.artifact_dir)).recommend(ids(0, 1, 3), 99).ranked
    items = [body["hero"], *(i for s in body["sections"] for i in s["items"])]
    assert len({i["film"]["id"] for i in items}) == len(items)
    for item in items:
        if item["hybridRank"] is not None:
            expected = ranked[item["hybridRank"] - 1]
            assert item["film"]["id"] == expected.title_id
            assert item["score"]["value"] == pytest.approx(expected.score, abs=1e-15)
            assert item["score"]["type"] == "liked_probability"
            assert sum(item["score"]["parts"].values()) == pytest.approx(expected.score)
        else:
            assert item["score"]["type"] == "cosine_similarity"


def test_sections_come_in_display_order(client):
    body = post(client, picks=ids(0, 1, 3), shelfSize=3).json()
    order = ["because_you_liked", "explore", "fan_favorites", "something_different"]
    found = [s["id"] for s in body["sections"]]
    assert found == [s for s in order if s in found]
    assert {*found, *(h["id"] for h in body["hiddenSections"])} == set(order)


def test_no_picks_is_a_valid_request(client):
    body = post(client, picks=[]).json()
    assert body["scenario"] == "no_picks" and body["heroStrategy"] == "top_ranked"
    assert body["taste"] == {"tone": None}


def test_everything_picked_gives_an_empty_page_not_an_error(client):
    response = post(client, picks=ids(*range(TITLES)))
    assert response.status_code == 200
    assert response.json()["hero"] is None and response.json()["sections"] == []


def test_the_server_remembers_nothing(client):
    first = post(client, picks=ids(0, 2, 4)).json()
    post(client, picks=ids(1, 3), hidden=ids(5))
    assert post(client, picks=ids(0, 2, 4)).json() == first


# ---------------------------------------------------------------------------------- errors
@pytest.mark.parametrize(
    ("body", "field"),
    [
        ({}, "picks"),
        ({"picks": "tt0000001"}, "picks"),
        ({"picks": ["59315"]}, "picks.0"),
        ({"picks": ids(0) * 119}, "picks"),
        ({"picks": [], "shelfSize": 0}, "shelfSize"),
        ({"picks": [], "shelfSize": 11}, "shelfSize"),
        ({"picks": [], "userId": 7}, "userId"),
        ({"picks": ids(0), "hidden": ids(0)}, None),
    ],
)
def test_invalid_bodies(client, body, field):
    response = client.post(PICKS_URL, json=body)
    error = response.json()["error"]
    assert response.status_code == 422 and error["code"] == "validation_error"
    assert error["details"][0]["field"] == field


def test_unknown_titles_are_named(client):
    error = post(client, picks=[title_id(0), "tt9999999"]).json()["error"]
    assert error["code"] == "unknown_title"
    assert error["details"] == [{"field": None, "message": "tt9999999"}]


def test_errors_share_one_shape(client):
    responses = {
        "not_found": client.get("/nowhere"),
        "method_not_allowed": client.get(PICKS_URL),
        "validation_error": client.post(PICKS_URL, content="{not json"),
    }
    for code, response in responses.items():
        assert set(response.json()) == {"error"}
        assert set(response.json()["error"]) == {"code", "message", "details"}
        assert response.json()["error"]["code"] == code
    assert responses["method_not_allowed"].headers["allow"] == "POST"


def test_a_crash_shows_no_internals(settings, monkeypatch):
    app = create_app(settings)
    with TestClient(app, raise_server_exceptions=False) as client:
        monkeypatch.setattr(app.state.service.pages, "build", lambda *_: 1 / 0)
        response = post(client, picks=[])
    assert response.status_code == 500
    assert response.json()["error"]["code"] == "internal_error"
    assert "division" not in response.text


# --------------------------------------------------------------------------------- catalog
def test_health_and_catalog(client):
    health = client.get("/health").json()
    assert health["status"] == "ok" and health["trainingCutoff"] == "2022-07-01"
    assert (health["titles"], health["ratedTitles"]) == (TITLES, RATED)
    assert len(client.get("/api/v1/catalog").json()["items"]) == TITLES


def test_a_missing_poster_is_a_missing_key_not_null(client):
    assert client.get("/api/v1/catalog").json()["usesTmdb"] is True
    films = client.get("/api/v1/catalog").json()["items"]
    assert "posterUrl" in films[0] and "posterUrl" not in films[3]
    body = post(client, picks=ids(1), shelfSize=10).json()
    shown = [body["hero"], *(i for s in body["sections"] for i in s["items"])]
    film = next(i["film"] for i in shown if i["film"]["id"] == title_id(3))
    assert "posterUrl" not in film
    explore = next(s for s in post(client, picks=ids(0)).json()["sections"] if s["id"] == "explore")
    unrated = explore["items"][0]
    assert unrated["hybridRank"] is None  # null on purpose: the key stays


@pytest.mark.parametrize(
    ("params", "expected"),
    [
        ({"q": "spiderman"}, ids(0, 1)),
        ({"q": "Spider-Man"}, ids(0, 1)),
        ({"q": "amaz spid"}, ids(1)),
        ({"q": "eternals"}, ids(2)),
        ({"q": "spider", "kind": "series"}, []),
        ({"q": "spider", "limit": 1}, ids(0)),
        ({"q": "spider-man 2001"}, ids(1)),
        ({"q": "?!"}, []),
    ],
)
def test_search(client, params, expected):
    items = client.get("/api/v1/movies/search", params=params).json()["items"]
    assert [film["id"] for film in items] == expected


@pytest.mark.parametrize("params", [{}, {"q": ""}, {"q": "x" * 101}, {"q": "a", "kind": "book"}])
def test_bad_searches(client, params):
    assert client.get("/api/v1/movies/search", params=params).status_code == 422


def test_a_hidden_title_appears_nowhere(settings):
    with TestClient(create_app(replace(settings, hidden_titles=(title_id(0),)))) as client:
        texts = [client.get(f"/api/v1/{path}").text for path in ("catalog", "heroes")]
        texts.append(post(client, picks=ids(1, 3), shelfSize=10).text)
        assert client.get("/health").json()["titles"] == TITLES - 1
        assert client.get(f"/artwork/posters/{title_id(0)}.jpg").status_code == 404
        assert client.get(f"/api/v1/titles/{title_id(0)}").status_code == 404
        related = client.get(f"/api/v1/titles/{title_id(2)}").json()["related"]
        assert related["titleIds"] == ids(4)
        for body in ({"picks": ids(0, 1)}, {"picks": ids(1), "hidden": ids(0)}):
            assert post(client, **body).json()["error"]["code"] == "unknown_title"
    assert all(title_id(1) in text and title_id(0) not in text for text in texts[:2])
    assert title_id(0) not in texts[2]


def test_heroes_keep_lead_and_major_roles_only(client):
    assert client.get("/api/v1/heroes").json()["items"] == [
        {"id": "even", "name": "Even", "kind": "character",
         "titles": [{"id": title_id(0), "role": "lead"}]},
        {"id": "odd", "name": "Odd", "kind": "mantle",
         "titles": [{"id": title_id(1), "role": "major"}]},
    ]  # fmt: skip


def test_title_details(client):
    details = client.get(f"/api/v1/titles/{title_id(2)}").json()
    assert details["related"] == {"basis": "characters", "titleIds": ids(4, 0)}
    assert details["cast"] == [
        {"name": "Even", "actor": "A", "characterId": "even",
         "portraitUrl": "/artwork/portraits/7.jpg"},
        {"name": "A Voice", "actor": "B", "characterId": None, "portraitUrl": None},
    ]  # fmt: skip
    missing = client.get("/api/v1/titles/tt9999999")
    assert missing.status_code == 404 and missing.json()["error"]["code"] == "not_found"
    assert client.get("/api/v1/titles/59315").status_code == 422


def test_catalog_without_tmdb_serves_no_artwork(settings, tmp_path):
    films = json.loads(settings.catalog_path.read_text())
    for film in films:
        film.pop("posterUrl", None), film.pop("backdropUrl", None)
    path = tmp_path / "no_tmdb.json"
    path.write_text(json.dumps(films))

    with TestClient(create_app(replace(settings, catalog_path=path))) as client:
        assert client.get("/api/v1/catalog").json()["usesTmdb"] is False
        # The image file is there, but this catalog must not lead to it.
        assert client.get(f"/artwork/posters/{title_id(0)}.jpg").status_code == 404
        assert post(client, picks=ids(0, 1, 3)).status_code == 200


def test_artwork_serves_known_posters_only(client):
    image = client.get(f"/artwork/posters/{title_id(0)}.jpg")
    assert image.content == b"jpeg" and image.headers["content-type"] == "image/jpeg"
    assert client.get("/artwork/portraits/7.jpg").content == b"face"
    for path in (
        "/artwork/portraits/8.jpg",  # a file, but nobody in the catalog
        f"/artwork/posters/{title_id(1)}.jpg",  # known title, no file
        "/artwork/posters/..%2Fsecret.txt",
        f"/artwork/posters/{title_id(0)}.png",
    ):
        assert client.get(path).status_code == 404
    assert client.get("/artwork/other/x.jpg").status_code == 422


# ------------------------------------------------------------------------ startup, contract
def test_model_is_loaded_once_and_a_bad_file_stops_the_start(tmp_path, monkeypatch):
    import recsys.api.app as module

    settings = Settings(**write_files(tmp_path))
    calls, load = [], module.load_artifact
    monkeypatch.setattr(module, "load_artifact", lambda path: calls.append(path) or load(path))
    with TestClient(create_app(settings)) as client:
        for _ in range(3):
            post(client, picks=ids(0))
    assert len(calls) == 1

    films = json.loads(settings.catalog_path.read_text())
    settings.catalog_path.write_text(json.dumps(films[1:]))
    with pytest.raises(RuntimeError, match="different titles"), TestClient(create_app(settings)):
        pass


def test_the_api_loads_no_training_code():
    code = (
        "import sys, recsys.api.app;"
        "bad = {'torch','pandas','scipy','yaml','pyarrow','matplotlib'};"
        "print(sorted(bad & {m.split('.')[0] for m in sys.modules}),"
        "sorted({'.'.join(m.split('.')[:2]) for m in sys.modules if m.startswith('recsys.')}))"
    )
    out = subprocess.check_output([sys.executable, "-c", code], text=True).strip()
    assert out == "[] ['recsys.api', 'recsys.serving']"


def test_the_contract_of_the_frontend_is_up_to_date():
    """If this fails: scripts/export_openapi.py, then `npm run api:types` in frontend/."""
    sys.path.insert(0, str(REPO_ROOT / "scripts"))
    from export_openapi import OPENAPI_PATH, openapi_text

    assert OPENAPI_PATH.read_text() == openapi_text()


def test_openapi_documents_every_endpoint_and_error(client):
    schema = client.get("/openapi.json").json()
    assert set(schema["paths"]) == {
        "/health", "/api/v1/catalog", "/api/v1/movies/search", "/api/v1/heroes",
        "/api/v1/titles/{title_id}", "/api/v1/recommendations/from-picks",
        "/artwork/{kind}/{file_name}",
    }  # fmt: skip
    invalid = schema["paths"][PICKS_URL]["post"]["responses"]["422"]
    assert invalid["content"]["application/json"]["schema"]["$ref"].endswith("/ErrorResponse")


REAL = Settings()


@pytest.mark.skipif(
    not (REAL.artifact_dir.exists() and REAL.catalog_path.exists()), reason="needs the real model"
)
def test_the_real_model_serves_an_x_men_fan():
    with TestClient(create_app(REAL)) as client:
        body = post(client, picks=["tt0290334", "tt1877832", "tt1270798"]).json()
        assert len(client.get("/api/v1/catalog").json()["items"]) == 117  # without Big Hero 6
    assert body["hero"]["film"]["title"] == "Logan"
    assert body["hero"]["explanation"]["sharedCharacters"]
    assert [s["id"] for s in body["sections"]] == [
        "because_you_liked", "explore", "fan_favorites", "something_different",
    ]  # fmt: skip


# -------------------------------------------------------------------- configuration, container
def test_settings_come_from_the_environment(monkeypatch):
    monkeypatch.setenv("RECSYS_ARTIFACT_DIR", "/somewhere/model")
    monkeypatch.setenv("RECSYS_MODEL_VERSION", "v1")
    monkeypatch.setenv("RECSYS_CORS_ORIGINS", "https://a.example/, http://localhost:5173")
    monkeypatch.setenv("RECSYS_IMAGES_DIR", "")  # empty counts as not set
    settings = Settings.from_environment()
    assert str(settings.artifact_dir) == "/somewhere/model" and settings.model_version == "v1"
    assert settings.cors_origins == ("https://a.example", "http://localhost:5173")
    assert settings.images_dir == Settings().images_dir


def test_another_model_version_stops_the_start(settings):
    version = load_artifact(settings.artifact_dir).manifest["model_version"]
    with TestClient(create_app(replace(settings, model_version=version))) as client:
        assert client.get("/health").json()["modelVersion"] == version
    wrong = create_app(replace(settings, model_version="other"))
    with pytest.raises(RuntimeError, match="Expected model other"), TestClient(wrong):
        pass


def test_browsers_on_other_sites_are_allowed_only_when_listed(settings, client):
    ask = {"Origin": "https://app.example", "Access-Control-Request-Method": "POST"}
    assert "access-control-allow-origin" not in client.options(PICKS_URL, headers=ask).headers
    app = create_app(replace(settings, cors_origins=("https://app.example",)))
    with TestClient(app) as open_client:
        allowed = open_client.options(PICKS_URL, headers=ask)
        assert allowed.headers["access-control-allow-origin"] == "https://app.example"
        other = open_client.options(PICKS_URL, headers=ask | {"Origin": "https://bad.example"})
        assert "access-control-allow-origin" not in other.headers


def test_healthcheck_without_a_server_is_unhealthy():
    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))  # bound but not listening: connections are refused
        assert not is_healthy(free.getsockname()[1])


def test_the_image_installs_no_training_packages():
    project = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text())["project"]
    names = {re.split(r"[><=\[]", d)[0] for d in project["dependencies"]}
    assert names == {"numpy", "fastapi", "uvicorn", "uvloop", "httptools"}


def test_docker_gets_only_listed_files():
    lines = (REPO_ROOT / ".dockerignore").read_text().splitlines()
    rules = [line for line in lines if line and not line.startswith("#")]
    assert rules[0] == "*"  # everything is out unless a later line lets it in
    allowed = [rule for rule in rules if rule.startswith("!")]
    assert not [rule for rule in allowed if re.search(r"env|context/|CLAUDE|images|raw", rule)]
