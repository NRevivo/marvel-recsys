from pathlib import Path

import pytest

from recsys.data.artwork import (
    build_details_request,
    build_find_request,
    image_url,
    pick_artwork,
    pick_details,
    read_tmdb_credential,
)

MOVIE_HIT = {"id": 1726, "poster_path": "/iron.jpg", "backdrop_path": "/iron_bg.jpg"}
TV_HIT = {"id": 84958, "poster_path": "/loki.jpg", "backdrop_path": None}


def test_pick_artwork_takes_movie_for_film():
    found = {"movie_results": [MOVIE_HIT], "tv_results": []}
    assert pick_artwork(found, "film") == {
        "tmdb_id": 1726,
        "tmdb_type": "movie",
        "poster_path": "/iron.jpg",
        "backdrop_path": "/iron_bg.jpg",
    }


def test_pick_artwork_takes_tv_for_series_and_keeps_missing_backdrop():
    found = {"movie_results": [], "tv_results": [TV_HIT]}
    picked = pick_artwork(found, "series")
    assert picked["tmdb_type"] == "tv"
    assert picked["backdrop_path"] is None


def test_pick_artwork_reports_the_other_type_when_kind_is_wrong():
    # A series id that TMDB knows as a movie must come back marked "movie", so the script flags it.
    found = {"movie_results": [MOVIE_HIT], "tv_results": []}
    assert pick_artwork(found, "series")["tmdb_type"] == "movie"


def test_pick_artwork_not_found():
    assert pick_artwork({"movie_results": [], "tv_results": []}, "film")["tmdb_id"] is None


def test_v4_token_goes_in_header_and_v3_key_in_query():
    v4 = build_find_request("tt0371746", "eyJhbGciOi.token")
    assert v4.get_header("Authorization") == "Bearer eyJhbGciOi.token"
    assert "api_key" not in v4.full_url

    v3 = build_find_request("tt0371746", "0123456789abcdef0123456789abcdef")
    assert v3.get_header("Authorization") is None
    assert "api_key=0123456789abcdef0123456789abcdef" in v3.full_url
    assert v3.full_url.startswith("https://api.themoviedb.org/3/find/tt0371746?")


def test_image_url():
    assert image_url("/iron.jpg", "w500") == "https://image.tmdb.org/t/p/w500/iron.jpg"


def test_credential_read_from_env_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.delenv("TMDB_API_KEY", raising=False)
    env_file = tmp_path / ".env"
    env_file.write_text('OTHER=1\nTMDB_API_KEY="abc"\n')
    assert read_tmdb_credential(env_file) == "abc"


def test_missing_credential_raises(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.delenv("TMDB_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="TMDB_API_KEY"):
        read_tmdb_credential(tmp_path / ".env")


def test_pick_details_keeps_runtime_for_film_and_seasons_for_series():
    film = {"overview": "A man builds a suit.", "runtime": 126, "number_of_seasons": None}
    assert pick_details(film, "movie") == {
        "overview": "A man builds a suit.",
        "runtime_minutes": 126,
        "seasons": None,
    }
    series = {"overview": "", "number_of_seasons": 2, "episode_run_time": [50]}
    assert pick_details(series, "tv") == {"overview": None, "runtime_minutes": None, "seasons": 2}


def test_details_request_url():
    request = build_details_request("tv", 84958, "eyJtoken")
    assert request.full_url == "https://api.themoviedb.org/3/tv/84958?language=en-US"
