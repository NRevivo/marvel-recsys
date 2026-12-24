"""Load MovieLens ratings for the Marvel films and apply the user and film rules.

`ratings.csv` has 32 million rows (877MB), so it is read with DuckDB, which filters while it
scans and never loads the whole file into memory.
"""

from dataclasses import dataclass
from pathlib import Path

import duckdb
import pandas as pd

RATINGS_CSV_COLUMNS = {
    "userId": "INTEGER",
    "movieId": "INTEGER",
    "rating": "DOUBLE",
    "timestamp": "BIGINT",
}


@dataclass(frozen=True)
class RatingCounts:
    """Size of a ratings table at one step of the filtering."""

    step: str
    num_ratings: int
    num_users: int
    num_movies: int

    def __str__(self) -> str:
        return (
            f"{self.step:<32} {self.num_ratings:>9,} ratings "
            f"{self.num_users:>7,} users {self.num_movies:>4} films"
        )


def count_ratings(ratings: pd.DataFrame, step: str) -> RatingCounts:
    return RatingCounts(
        step=step,
        num_ratings=len(ratings),
        num_users=ratings["user_id"].nunique(),
        num_movies=ratings["movie_id"].nunique(),
    )


def load_ratings_for_movies(ratings_path: Path, movie_ids: list[int]) -> pd.DataFrame:
    """Read only the ratings of the given films.

    Returns columns: user_id, movie_id, rating (0.5 to 5.0), timestamp (Unix seconds).
    Sorted by user, time and film. The film matters: many ratings share a second, and without it
    their order changes from build to build, and with it the last digits of a trained model.
    """
    if not movie_ids:
        raise ValueError("No movie ids given")
    query = """
        SELECT userId AS user_id, movieId AS movie_id, rating, timestamp
        FROM read_csv(?, header = true, columns = ?)
        WHERE movieId IN (SELECT UNNEST(?::INTEGER[]))
        ORDER BY user_id, timestamp, movie_id
    """
    connection = duckdb.connect()
    ratings = connection.execute(query, [str(ratings_path), RATINGS_CSV_COLUMNS, movie_ids]).df()
    return ratings.astype({"user_id": "int32", "movie_id": "int32", "rating": "float32"})


def filter_active_users(ratings: pd.DataFrame, min_ratings: int) -> pd.DataFrame:
    """Keep users with at least `min_ratings` ratings."""
    ratings_per_user = ratings.groupby("user_id")["movie_id"].transform("size")
    return ratings[ratings_per_user >= min_ratings]


def filter_rated_movies(ratings: pd.DataFrame, min_ratings: int) -> pd.DataFrame:
    """Keep films with at least `min_ratings` ratings."""
    ratings_per_movie = ratings.groupby("movie_id")["user_id"].transform("size")
    return ratings[ratings_per_movie >= min_ratings]


def filter_until_stable(
    ratings: pd.DataFrame, min_user_ratings: int, min_movie_ratings: int
) -> tuple[pd.DataFrame, list[RatingCounts]]:
    """Apply the user rule, then the film rule, and repeat until nothing changes.

    The rules interact: dropping a film can push a user below `min_user_ratings`, and
    dropping users can push a film below `min_movie_ratings`. Repeating until stable
    guarantees both rules hold on the final table (the "k-core" of the data).
    Returns the filtered ratings and the counts after every step.
    """
    history = []
    round_number = 1
    while True:
        size_before = len(ratings)
        ratings = filter_active_users(ratings, min_user_ratings)
        history.append(count_ratings(ratings, f"round {round_number}: users >= {min_user_ratings}"))
        ratings = filter_rated_movies(ratings, min_movie_ratings)
        history.append(
            count_ratings(ratings, f"round {round_number}: films >= {min_movie_ratings}")
        )
        if len(ratings) == size_before:
            return ratings.reset_index(drop=True), history
        round_number += 1
