"""Titles related to one title, for its page in the app. The same for every visitor.

This is not the recommender: it answers "what is close to this film", not "what will this
person like". The weights are a judgment and were not measured: the ratings say who liked what,
not which films belong together.
"""

import pandas as pd

from recsys.features.content import cosine_similarity_matrix

# Shares of the similarity between two titles. The recommender uses characters only; here a
# little style orders titles with the same characters, and helps those that share none.
RELATED_WEIGHTS = {"character": 0.8, "style": 0.1, "genre": 0.1}
MAX_RELATED = 6


def related_titles(vectors: pd.DataFrame, limit: int = MAX_RELATED) -> dict[str, dict]:
    """Per title: the closest others, those that share a character first.

    `vectors` come from build_content_vectors_from_files with RELATED_WEIGHTS. `basis` says what
    the page may claim: "style" when no other title has a character of this one.
    """
    similarity = cosine_similarity_matrix(vectors)
    characters = vectors.filter(regex="^character:")
    shares_character = characters @ characters.T > 0

    related = {}
    for title_id in vectors.index:
        others = similarity.loc[title_id].drop(title_id).sort_values(ascending=False, kind="stable")
        shares = shares_character.loc[title_id, others.index]
        ordered = [*others.index[shares], *others.index[~shares]]
        basis = "characters" if shares.any() else "style"
        related[title_id] = {"basis": basis, "titleIds": ordered[:limit]}
    return related
