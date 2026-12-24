import pandas as pd

from recsys.features.related import related_titles


def test_shared_characters_come_before_a_similar_style():
    vectors = pd.DataFrame(
        {
            "character:Thor": [0.8, 0.8, 0.0, 0.0],
            "character:Loki": [0.0, 0.3, 0.0, 0.0],
            "character:Blade": [0.0, 0.0, 0.8, 0.0],
            "style:action": [0.4, -0.4, 0.4, 0.4],
        },
        index=["thor", "ragnarok", "blade", "eternals"],
    )
    related = related_titles(vectors)
    # Ragnarok shares Thor, so it is first although its style is the opposite.
    assert related["thor"]["titleIds"][0] == "ragnarok"
    assert related["thor"]["basis"] == "characters"
    # Nobody else has Blade: the page must not claim a shared character.
    assert related["blade"]["basis"] == "style"
    assert related["blade"]["titleIds"] == ["eternals", "thor", "ragnarok"]
    assert related_titles(vectors, limit=1)["thor"]["titleIds"] == ["ragnarok"]
