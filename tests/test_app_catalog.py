from pathlib import Path

import pandas as pd
from PIL import Image

from recsys.data.app_catalog import (
    CARD_PALETTE,
    build_app_catalog,
    details_from_tmdb,
    details_without_tmdb,
    format_runtime,
    poster_color,
)


def test_format_runtime():
    assert format_runtime("film", 126, None) == "2h 6m"
    assert format_runtime("film", 45, None) == "45m"
    assert format_runtime("film", None, None) == ""
    assert format_runtime("series", None, 1) == "1 season"
    assert format_runtime("series", None, 3) == "3 seasons"
    assert format_runtime("series", None, None) == "Series"


def test_poster_color_is_darkened_average(tmp_path: Path):
    Image.new("RGB", (10, 15), (200, 100, 0)).save(tmp_path / "p.jpg", quality=100)
    # 200 * 0.45 = 90 = 0x5a, 100 * 0.45 = 45 = 0x2d (JPEG may move a value by 1)
    color = poster_color(tmp_path / "p.jpg")
    assert abs(int(color[1:3], 16) - 0x5A) <= 1 and abs(int(color[3:5], 16) - 0x2D) <= 1
    assert poster_color(tmp_path / "missing.jpg") == "#2a2a2e"


def small_catalog() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "imdb_id": ["tt1", "tt2"],
            "kind": ["film", "series"],
            "title": ["Small Film", "Big Show"],
            "year": [2010, 2021],
            "imdb_genres": ["Action,Comedy", ""],
            "imdb_votes": [10, 500],
        }
    )


STYLE = pd.DataFrame({"imdb_id": ["tt1"], "dark_tone": [3]})


def test_build_app_catalog_joins_and_sorts_by_votes(tmp_path: Path):
    artwork = pd.DataFrame(
        {
            "imdb_id": ["tt1", "tt2"],
            "kind": ["film", "series"],
            "overview": ["A film.", None],
            "runtime_minutes": pd.array([95, None], dtype="Int64"),
            "seasons": pd.array([None, 2], dtype="Int64"),
        }
    )
    records = build_app_catalog(small_catalog(), STYLE, details_from_tmdb(artwork, tmp_path))

    assert [r["id"] for r in records] == ["tt2", "tt1"]  # more votes first
    show, film = records
    assert show["runtime"] == "2 seasons" and show["genres"] == [] and show["blurb"] == ""
    assert show["tone"] == 0.5  # no style row: neutral
    assert film["runtime"] == "1h 35m" and film["genres"] == ["Action", "Comedy"]
    assert film["tone"] == 1.0
    assert film["posterUrl"] == "/artwork/posters/tt1.jpg"


def test_catalog_without_tmdb_has_no_description_image_or_poster_color():
    details = details_without_tmdb(small_catalog(), pd.Series({"tt1": 95}))
    show, film = build_app_catalog(small_catalog(), STYLE, details)

    assert film["runtime"] == "1h 35m" and show["runtime"] == "Series"
    assert film["genres"] == ["Action", "Comedy"] and film["tone"] == 1.0
    for record in (show, film):
        assert record["blurb"] == "" and record["color"] in CARD_PALETTE
        assert "posterUrl" not in record and "backdropUrl" not in record
