"""Read-only catalog behind the API: titles, search and characters. Loaded once at startup."""

import json
import re
import unicodedata
from collections.abc import Collection
from pathlib import Path

from recsys.serving.page import character_id

HERO_KINDS = ("character", "mantle")  # the kinds the content model uses
HERO_ROLES = ("lead", "major")


class Catalog:
    def __init__(self, films: list[dict], characters: list[dict]) -> None:
        self.films = films  # most-voted first
        self.by_id = {film["id"]: film for film in films}
        # The export without TMDB gives no title an image (scripts/export_app_catalog.py).
        self.uses_tmdb = any("posterUrl" in film for film in films)
        self.images = {
            url
            for film in films
            for url in (
                film.get("posterUrl"),
                film.get("backdropUrl"),
                *(member["portraitUrl"] for member in film["cast"]),
            )
            if url
        }
        self.heroes = _heroes(characters, set(self.by_id))
        self._search_index = [
            (film, (words := _words(f"{film['title']} {film['year']}")), "".join(words))
            for film in films
        ]

    def search(self, query: str, kind: str | None, limit: int) -> list[dict]:
        """Titles whose words start with the query's words, or that contain the query when
        spaces and punctuation are ignored ("spiderman" finds Spider-Man).

        Titles that start with the query come first, then the most-voted ones.
        """
        words = _words(query)
        joined = "".join(words)
        if not joined:
            return []
        found = [
            (not title_joined.startswith(joined), film)
            for film, title_words, title_joined in self._search_index
            if (kind is None or film["kind"] == kind)
            and (
                joined in title_joined
                or all(any(t.startswith(w) for t in title_words) for w in words)
            )
        ]
        found.sort(key=lambda match: match[0])  # stable: keeps the order by votes
        return [film for _, film in found[:limit]]

    def details(self, title_id: str) -> dict | None:
        """The main characters of a title and the titles related to it, both made offline."""
        film = self.by_id.get(title_id)
        if film is None:
            return None
        related = [t for t in film["related"]["titleIds"] if t in self.by_id]
        return {"cast": film["cast"], "related": film["related"] | {"titleIds": related}}

    def tone(self, title_ids: list[str]) -> float | None:
        """Mean light-to-dark tone of the titles (0 to 1)."""
        tones = [self.by_id[t]["tone"] for t in title_ids]
        return round(sum(tones) / len(tones), 2) if tones else None


def load_catalog(
    catalog_path: Path, characters_path: Path, title_ids: list[str], hidden: Collection[str] = ()
) -> Catalog:
    """The catalog without the `hidden` titles.

    Fails at startup, with the cause, when the files and the model do not belong together.
    """
    try:
        films = json.loads(Path(catalog_path).read_text())
        characters = json.loads(Path(characters_path).read_text())["characters"]
    except OSError as error:
        raise RuntimeError(
            f"Cannot read {error.filename}. Create the catalog with scripts/export_app_catalog.py"
        ) from error
    if different := sorted({film["id"] for film in films} ^ set(title_ids)):
        raise RuntimeError(f"The catalog and the model have different titles: {different[:5]}")
    if any("related" not in film or "cast" not in film for film in films):
        raise RuntimeError("The catalog is too old. Run scripts/export_app_catalog.py again")
    return Catalog([film for film in films if film["id"] not in hidden], characters)


def _heroes(characters: list[dict], shown: set[str]) -> list[dict]:
    heroes = []
    for entry in characters:
        titles = [
            {"id": t["imdb_id"], "role": t["role"]}
            for t in entry["titles"]
            if t["role"] in HERO_ROLES and t["imdb_id"] in shown
        ]
        if entry["kind"] in HERO_KINDS and titles:
            hero = {"id": character_id(entry["name"]), "name": entry["name"], "titles": titles}
            heroes.append(hero | {"kind": entry["kind"]})
    # Most lead roles first; then by name, so the order never depends on the file.
    return sorted(heroes, key=lambda h: (-sum(t["role"] == "lead" for t in h["titles"]), h["name"]))


def _words(text: str) -> list[str]:
    plain = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    return re.findall(r"[a-z0-9]+", plain)
