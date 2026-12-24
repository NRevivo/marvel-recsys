"""The main characters of each title, for its page in the app. From TMDB's credits.

characters.json cannot give this list: it holds the characters that link titles to each other
for the model, so Black Panther has no Killmonger there. It is only used to recognize a
character, so that one character has one name and one id everywhere in the app.
"""

import json
import re
import urllib.request
from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd

from recsys.data.artwork import SSL_CONTEXT, build_request, get_json, image_url
from recsys.serving.page import character_id

PORTRAIT_SIZE = "w300_and_h300_face"  # a square that TMDB cuts around the face
MAX_CREDITS = 25  # kept per title: enough to skip the entries that are not characters
MAX_CHARACTERS = 8
THREADS = 4

# Credits that are not a character of their own.
NOT_A_CHARACTER = re.compile(
    r"^(young|additional voices|self|narrator)\b|\b(reference|double|performer)$|\s\d+$",
    re.IGNORECASE,
)
TITLE_WORD = re.compile(r"^(the|dr\.|doctor|professor|agent|baron) ", re.IGNORECASE)
KIND_ORDER = ("character", "villain", "mantle")  # a person before a name that several people used


def fetch_credits(artwork: pd.DataFrame, credential: str) -> dict[str, list[dict]]:
    """The first credits of every title, in TMDB's billing order."""

    def fetch(row) -> tuple[str, list[dict]]:
        # A series has one credit list per season; "aggregate" is all of them together.
        name = "credits" if row.tmdb_type == "movie" else "aggregate_credits"
        request = build_request(f"/{row.tmdb_type}/{int(row.tmdb_id)}/{name}", credential)
        return row.imdb_id, pick_credits(get_json(request))

    found = artwork[artwork["tmdb_id"].notna()]
    with ThreadPoolExecutor(THREADS) as pool:
        return dict(pool.map(fetch, found.itertuples(index=False)))


def pick_credits(response: dict) -> list[dict]:
    """Per actor: who they are and every part they play, the one with most episodes first."""
    return [
        {
            "person_id": entry["id"],
            "actor": entry["name"],
            "profile_path": entry.get("profile_path"),
            "parts": [
                role["character"]
                for role in entry.get("roles") or [{"character": entry.get("character")}]
                if role.get("character")
            ],
        }
        for entry in response.get("cast", [])[:MAX_CREDITS]
    ]


def download_portraits(
    credits: dict[str, list[dict]], person_ids: Iterable[int], out_dir: Path
) -> int:
    """Save out_dir/portraits/<person_id>.jpg for these people; files that exist are skipped."""
    folder = out_dir / "portraits"
    folder.mkdir(parents=True, exist_ok=True)
    paths = {c["person_id"]: c["profile_path"] for entries in credits.values() for c in entries}
    missing = [p for p in sorted(set(person_ids)) if not (folder / f"{p}.jpg").exists()]

    def download(person_id: int) -> None:
        url = image_url(paths[person_id], PORTRAIT_SIZE)
        with urllib.request.urlopen(url, timeout=30, context=SSL_CONTEXT) as response:
            (folder / f"{person_id}.jpg").write_bytes(response.read())

    with ThreadPoolExecutor(THREADS) as pool:
        list(pool.map(download, missing))
    return len(missing)


def main_characters(entries: list[dict], known: list[dict], is_animated: bool) -> list[dict]:
    """Up to MAX_CHARACTERS of one title: name, actor, person_id and, if known, character_id.

    `known` is what characters.json has for this title. `person_id` is None when there is no
    photo to show: the face of a voice actor is not the face of the character.
    """
    characters = {}
    for entry in entries:
        part = next((p for p in entry["parts"] if _is_character(p)), None)
        if part is None:
            continue
        match = _find_known(part, known)
        name = match["name"] if match else _clean(part).split(" / ")[0]
        is_voice = is_animated or "(voice)" in part.split(" / ")[0]
        has_photo = entry["profile_path"] and not is_voice
        character = {
            "name": name,
            "actor": entry["actor"],
            "person_id": entry["person_id"] if has_photo else None,
            "character_id": character_id(name) if match else None,
        }
        characters.setdefault(name, character)  # the first of several actors of one character
    return list(characters.values())[:MAX_CHARACTERS]


def load_known_characters(path: Path) -> dict[str, list[dict]]:
    """The entries of characters.json that are a character, per title."""
    known: dict[str, list[dict]] = {}
    for entry in json.loads(path.read_text())["characters"]:
        if entry["kind"] in KIND_ORDER:
            for title in entry["titles"]:
                known.setdefault(title["imdb_id"], []).append(entry)
    for entries in known.values():
        entries.sort(key=lambda entry: KIND_ORDER.index(entry["kind"]))
    return known


def _is_character(part: str) -> bool:
    return not NOT_A_CHARACTER.search(_clean(part).split(" / ")[0])


def _clean(part: str) -> str:
    """James 'Rhodey' Rhodes (voice) -> James Rhodes"""
    part = re.sub(r"\([^)]*\)|(?<!\w)['‘\"][^'’\"]+['’\"](?!\w)", " ", part)
    return re.sub(r"\s+", " ", part).strip()


def _find_known(part: str, known: list[dict]) -> dict | None:
    """'Professor Charles Xavier' and 'Spider-Man / Peter Parker' are both known by a name."""
    names = _clean(part).split(" / ")
    names = {name.lower() for name in [*names, *(TITLE_WORD.sub("", n) for n in names)]}
    return next((entry for entry in known if entry["name"].lower() in names), None)
