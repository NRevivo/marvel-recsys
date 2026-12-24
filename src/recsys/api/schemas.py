"""Request and response bodies. JSON uses camelCase, like the React types.

The React types are generated from these classes (scripts/export_openapi.py).
"""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator
from pydantic.alias_generators import to_camel

from recsys.serving.page import (
    HeroStrategy,
    HiddenReason,
    ReasonType,
    ScoringStrategy,
    SectionId,
)
from recsys.serving.scorer import Scenario

MAX_PICKS = 118  # every title: the size of the catalog is the only natural limit
MAX_HIDDEN = 118
TitleId = Annotated[str, StringConstraints(pattern=r"^tt\d{7,10}$")]


class ApiModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)


# --------------------------------------------------------------------------------- catalog
class Film(ApiModel):
    id: str = Field(description="IMDb id")
    imdb_id: str
    kind: Literal["film", "series"]
    title: str
    year: int
    runtime: str
    genres: list[str]
    tone: float = Field(description="0 = light, 1 = dark")
    blurb: str
    color: str
    poster_url: str | None = None
    backdrop_url: str | None = None


class CastMember(ApiModel):
    name: str = Field(description="The character")
    actor: str
    character_id: str | None = Field(
        description="The id used in `/heroes`, when it is a character the model knows"
    )
    portrait_url: str | None = Field(
        description="A photo of the actor. Null: none, or the actor is only a voice"
    )


class RelatedTitles(ApiModel):
    basis: Literal["characters", "style"] = Field(
        description="style: no other title shares a character with this one"
    )
    title_ids: list[str] = Field(description="IMDb ids, closest first")


class TitleDetails(ApiModel):
    cast: list[CastMember] = Field(description="Main characters, in billing order. May be empty")
    related: RelatedTitles


class CatalogResponse(ApiModel):
    uses_tmdb: bool = Field(description="Show the TMDB credit: images and texts come from TMDB")
    items: list[Film]


class SearchResponse(ApiModel):
    query: str
    items: list[Film]


class HeroTitle(ApiModel):
    id: str = Field(description="IMDb id")
    role: Literal["lead", "major"]


class HeroCharacter(ApiModel):
    id: str = Field(description="The id used in `sharedCharacters`")
    name: str
    kind: Literal["character", "mantle"]
    titles: list[HeroTitle]


class HeroesResponse(ApiModel):
    items: list[HeroCharacter]


# ------------------------------------------------------------------------- recommendations
class PicksRequest(ApiModel):
    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "examples": [
                {"picks": ["tt0290334", "tt1877832", "tt1270798"], "hidden": [], "shelfSize": 5}
            ]
        },
    )

    picks: list[TitleId] = Field(
        max_length=MAX_PICKS,
        description="Titles the visitor likes. Repeats count once; an empty list is allowed.",
    )
    hidden: list[TitleId] = Field(
        default_factory=list,
        max_length=MAX_HIDDEN,
        description='"Not for me": never returned. Does not change the scores.',
    )
    shelf_size: int = Field(default=5, ge=1, le=10)

    @model_validator(mode="after")
    def no_title_is_both(self) -> "PicksRequest":
        both = sorted(set(self.picks) & set(self.hidden))
        if both:
            raise ValueError(f"Titles cannot be picked and hidden: {', '.join(both)}")
        return self


class SharedCharacter(ApiModel):
    id: str
    name: str
    source_ids: list[str] = Field(description="Picks this character appears in")


class Explanation(ApiModel):
    """Facts for the UI to put into words."""

    reason_type: ReasonType
    scoring_strategy: ScoringStrategy
    source_ids: list[str] = Field(
        description="Picks that share a character with the title, strongest link first"
    )
    shared_characters: list[SharedCharacter] = Field(description="Up to 3, strongest first")


class Score(ApiModel):
    value: float
    type: Literal["liked_probability", "cosine_similarity"] = Field(
        description="Values of different types cannot be compared"
    )
    parts: dict[str, float] = Field(
        description="Share of each component (mf, bias, content); empty for cosine similarity"
    )


class RecommendedTitle(ApiModel):
    film: Film
    position: int = Field(description="Place on the shelf, from 1")
    hybrid_rank: int | None = Field(
        description="Place in the model's own ranking, from 1. Null: the title has no ratings"
    )
    score: Score
    explanation: Explanation


class ShelfSection(ApiModel):
    id: SectionId
    items: list[RecommendedTitle]


class HiddenShelf(ApiModel):
    id: SectionId
    reason: HiddenReason
    available: int = Field(description="Titles that were found")


class Taste(ApiModel):
    tone: float | None = Field(description="Mean tone of the picks; null without picks")


class RecommendationsResponse(ApiModel):
    # "model_" is a protected prefix in Pydantic; here it is just the model's version.
    model_config = ConfigDict(protected_namespaces=())

    model_version: str
    scenario: Scenario
    hero: RecommendedTitle | None
    hero_strategy: HeroStrategy
    sections: list[ShelfSection] = Field(description="In display order; hidden ones left out")
    hidden_sections: list[HiddenShelf]
    taste: Taste


# ------------------------------------------------------------------------ health and errors
class HealthResponse(ApiModel):
    model_config = ConfigDict(protected_namespaces=())

    status: Literal["ok"]
    model_version: str
    training_cutoff: str
    titles: int
    rated_titles: int


class ErrorDetail(ApiModel):
    field: str | None = None
    message: str


class ErrorBody(ApiModel):
    code: Literal[
        "validation_error", "unknown_title", "not_found", "method_not_allowed", "http_error",
        "internal_error",
    ]  # fmt: skip
    message: str
    details: list[ErrorDetail] = []


class ErrorResponse(ApiModel):
    error: ErrorBody
