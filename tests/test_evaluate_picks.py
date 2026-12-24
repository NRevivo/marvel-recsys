import sys

import pandas as pd
import pytest

from recsys.pipeline import REPO_ROOT

sys.path.insert(0, str(REPO_ROOT / "scripts"))
from evaluate_picks import replace_by_picks  # noqa: E402

HISTORY = pd.DataFrame(
    [(1, 10, 5.0, 1), (1, 20, 4.0, 2), (1, 30, 4.5, 3), (1, 40, 1.0, 4), (2, 10, 3.0, 9)],
    columns=["user_id", "movie_id", "rating", "timestamp"],
)


def test_the_real_user_is_gone_and_the_picks_are_nested_liked_films():
    table, ids = replace_by_picks(HISTORY, [1], (1, 3), 4.0)
    assert 1 not in set(table.user_id) and 2 in set(table.user_id)
    picks = {n: set(table[table.user_id == ids[1, n]].movie_id) for n in (1, 3)}
    assert picks[3] == {10, 20, 30}  # never the film rated 1.0
    assert len(picks[1]) == 1 and picks[1] < picks[3]


def test_a_user_with_too_few_liked_films_is_refused():
    with pytest.raises(ValueError, match="fewer than 5"):
        replace_by_picks(HISTORY, [1], (5,), 4.0)
