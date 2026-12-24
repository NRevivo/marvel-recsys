from recsys.data.cast import main_characters, pick_credits

PETER = {"name": "Peter Parker", "kind": "character"}
THOR = {"name": "Thor", "kind": "character"}
STRANGE = {"name": "Stephen Strange", "kind": "character"}
PANTHER = {"name": "Black Panther", "kind": "mantle"}


def credit(part: str, person_id: int = 1, photo: str | None = "/a.jpg") -> dict:
    return {"person_id": person_id, "actor": "Actor", "profile_path": photo, "parts": [part]}


def names(*parts: str, known: tuple = ()) -> list[str]:
    return [c["name"] for c in main_characters([credit(p) for p in parts], list(known), False)]


def test_a_known_character_has_one_name_and_an_id():
    for part in ("Spider-Man / Peter Parker", "Peter Parker / Spider-Man", "Peter Parker"):
        [found] = main_characters([credit(part)], [PETER], False)
        assert (found["name"], found["character_id"]) == ("Peter Parker", "peter-parker")
    assert names("Doctor Stephen Strange", known=(STRANGE,)) == ["Stephen Strange"]
    assert names("T'Challa / Black Panther", known=(PANTHER,)) == ["Black Panther"]


def test_part_of_a_name_is_not_the_character():
    # Both were wrong at first: Jane Foster became a second Thor and disappeared.
    found = names("Thor", "Jane Foster / The Mighty Thor", known=(THOR,))
    assert found == ["Thor", "Jane Foster"]


def test_other_names_are_the_first_one_without_a_nickname():
    parts = ("Lt. Col. James 'Rhodey' Rhodes", "T'Challa / X", "Miss Minutes (voice)")
    assert names(*parts) == ["Lt. Col. James Rhodes", "T'Challa", "Miss Minutes"]


def test_doubles_children_and_repeats_are_left_out():
    found = names("Hela", "Young Hela", "Additional Voices (voice)", "Hela", "Lion Guard 2")
    assert found == ["Hela"]
    assert names("Logan / X-24") == ["Logan"]


def test_a_voice_has_no_photo():
    def photo(part: str, is_animated: bool = False) -> int | None:
        return main_characters([credit(part, 5)], [], is_animated)[0]["person_id"]

    assert photo("Odin") == 5
    assert photo("Groot (voice)") is None and photo("Odin", is_animated=True) is None
    # Seen as himself; the voice is a second part.
    assert photo("Wade Wilson / Juggernaut (voice)") == 5
    assert main_characters([credit("Odin", photo=None)], [], False)[0]["person_id"] is None


def test_credits_of_a_film_and_of_a_series():
    film = {"cast": [{"id": 1, "name": "A", "character": "Thor", "profile_path": "/a.jpg"}]}
    assert pick_credits(film)[0]["parts"] == ["Thor"]
    roles = [{"character": "Loki"}, {"character": ""}, {"character": "Variant"}]
    series = {"cast": [{"id": 1, "name": "A", "roles": roles}]}
    assert pick_credits(series)[0]["parts"] == ["Loki", "Variant"]
