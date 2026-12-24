"""The "For you" page: one hero and four shelves around the unchanged hybrid ranking.

The model is not touched here. `HybridScorer.recommend` gives the full ranking; this module only
decides where each title is shown. The two orders are kept apart on every item:

    hybrid_rank   place in the model's own ranking (1 = best; None for titles without ratings)
    position      place on the shelf the visitor sees

Shelves, in display order (docs/PERSONALIZATION.md explains why):

    hero               see below
    because_you_liked  rated titles sharing a character with a pick, in hybrid order
    explore            titles without ratings sharing a character, by content similarity
    fan_favorites      the best of the hybrid ranking, in hybrid order
    something_different  rated titles sharing no character with any pick, in hybrid order

A title appears once. Titles are handed out in a fixed order that is not the display order:
hero, fan_favorites, because_you_liked, something_different, explore. Fan favorites comes
before the filtered shelves so that it stays the head of the validated ranking, minus only the hero.

Hero, first rule that finds a title:
    1. RELATED      at least 3 picks: the best hybrid title sharing a character with a pick
    2. TOP_RANKED   the best hybrid title (fewer picks: rule 1 was less accurate on validation)
    3. UNRATED      no rated title is left: the most similar title without ratings
    otherwise there is no hero (the visitor picked or hid everything).

A shelf with fewer than MIN_ITEMS titles is hidden, with the reason.
"""

import re
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass
from enum import StrEnum

import numpy as np

from recsys.serving.scorer import HybridScorer, RankedTitle, Scenario, SimilarTitle

MIN_ITEMS = 3
MIN_PICKS_FOR_RELATED_HERO = 3
MAX_SHARED_CHARACTERS = 3  # Endgame shares a dozen with The Avengers; the strongest are enough
CHARACTER_PREFIX = "character:"


class SectionId(StrEnum):
    BECAUSE_YOU_LIKED = "because_you_liked"
    EXPLORE = "explore"
    FAN_FAVORITES = "fan_favorites"
    SOMETHING_DIFFERENT = "something_different"


class HeroStrategy(StrEnum):
    RELATED = "related_to_picks"
    TOP_RANKED = "top_ranked"
    UNRATED = "similar_unrated"
    NONE = "none"


class ReasonType(StrEnum):
    """Why the title is in this place. The facts next to it say the rest."""

    SHARED_CHARACTERS = "shared_characters"
    FAN_FAVORITE = "fan_favorite"
    DIFFERENT_FROM_PICKS = "different_from_picks"


class ScoringStrategy(StrEnum):
    """What produced the score and the order."""

    HYBRID = "hybrid"  # MF fold-in + content
    BIAS_CONTENT = "bias_content"  # no rated pick: film bias + content
    BIAS = "bias"  # no picks: film bias, the same for everyone
    CONTENT_SIMILARITY = "content_similarity"  # titles without ratings


class HiddenReason(StrEnum):
    NO_PICKS = "no_picks"
    TOO_FEW_TITLES = "too_few_titles"


RATED_STRATEGY = {
    Scenario.NO_PICKS: ScoringStrategy.BIAS,
    Scenario.UNRATED_ONLY: ScoringStrategy.BIAS_CONTENT,
    Scenario.RATED_ONLY: ScoringStrategy.HYBRID,
    Scenario.MIXED: ScoringStrategy.HYBRID,
}


@dataclass(frozen=True)
class SharedCharacter:
    id: str
    name: str
    source_ids: list[str]  # picks this character appears in


@dataclass(frozen=True)
class Explanation:
    reason: ReasonType
    strategy: ScoringStrategy
    source_ids: list[str]  # picks connected to the title, strongest link first
    shared_characters: list[SharedCharacter]  # strongest first


@dataclass(frozen=True)
class PageItem:
    title_id: str
    position: int
    hybrid_rank: int | None
    score: float  # P(liked) for rated titles, cosine for CONTENT_SIMILARITY: not comparable
    parts: dict[str, float]
    explanation: Explanation


@dataclass(frozen=True)
class Section:
    id: SectionId
    items: list[PageItem]


@dataclass(frozen=True)
class HiddenSection:
    id: SectionId
    reason: HiddenReason
    available: int


@dataclass(frozen=True)
class Page:
    scenario: Scenario
    hero: PageItem | None
    hero_strategy: HeroStrategy
    sections: list[Section]
    hidden_sections: list[HiddenSection]


def character_id(name: str) -> str:
    """'Tony Stark' -> 'tony-stark'."""
    plain = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", plain).strip("-")


class PageBuilder:
    """Stateless after construction, like the scorer."""

    def __init__(self, scorer: HybridScorer) -> None:
        self.scorer = scorer
        artifact = scorer.artifact
        features = artifact.manifest["feature_schema"]["content_features"]
        columns = [i for i, name in enumerate(features) if name.startswith(CHARACTER_PREFIX)]
        self._names = [features[i].removeprefix(CHARACTER_PREFIX) for i in columns]
        self._character_ids = [character_id(name) for name in self._names]
        if len(set(self._character_ids)) != len(columns):
            raise ValueError("Two characters have the same id")
        # Titles x characters: how much of the title's content vector the character is.
        self._cast = artifact.content[:, columns]
        self._title_ids = artifact.title_ids
        self._row_of = {title_id: row for row, title_id in enumerate(self._title_ids)}

    def build(self, picks: Iterable[str], hidden: Iterable[str] = (), size: int = 5) -> Page:
        """The page for these picks. Unknown ids raise UnknownTitleError."""
        if size < 1:
            raise ValueError("size must be at least 1")
        picks = list(dict.fromkeys(picks))
        result = self.scorer.recommend(picks, k=len(self._title_ids), hidden=hidden)
        rows = [self._row_of[p] for p in picks]
        # A title is related to the picks when they share at least one character.
        links = self._cast @ self._cast[rows].T  # titles x picks, all entries >= 0
        related = {t for t, linked in zip(self._title_ids, links.any(1), strict=True) if linked}
        rank = {title.title_id: i for i, title in enumerate(result.ranked, start=1)}
        strategy = RATED_STRATEGY[result.scenario]

        def item(title: RankedTitle | SimilarTitle, position: int, reason: ReasonType) -> PageItem:
            sources, shared = self._connection(title.title_id, picks, rows, links)
            is_rated = isinstance(title, RankedTitle)
            return PageItem(
                title_id=title.title_id,
                position=position,
                hybrid_rank=rank.get(title.title_id),
                score=title.score if is_rated else title.similarity,
                parts=title.parts if is_rated else {},
                explanation=Explanation(
                    reason=reason,
                    strategy=strategy if is_rated else ScoringStrategy.CONTENT_SIMILARITY,
                    source_ids=sources,
                    shared_characters=shared,
                ),
            )

        hero, hero_strategy = _choose_hero(result.ranked, result.unrated, related, len(picks))
        used = {hero.title_id} if hero else set()
        chosen = {}
        # The order of these lines is the deduplication rule.
        rated = result.ranked
        chosen[SectionId.FAN_FAVORITES] = _take(rated, used, size)
        chosen[SectionId.BECAUSE_YOU_LIKED] = _take(rated, used, size, lambda t: t in related)
        chosen[SectionId.SOMETHING_DIFFERENT] = (
            _take(rated, used, size, lambda t: t not in related) if picks else []
        )
        chosen[SectionId.EXPLORE] = _take(result.unrated, used, size, lambda t: t in related)

        reasons = {
            SectionId.FAN_FAVORITES: ReasonType.FAN_FAVORITE,
            SectionId.SOMETHING_DIFFERENT: ReasonType.DIFFERENT_FROM_PICKS,
        }
        sections, hidden_sections = [], []
        for section in SectionId:  # display order
            titles = chosen[section]
            if len(titles) < min(MIN_ITEMS, size):
                needs_picks = section is not SectionId.FAN_FAVORITES and not picks
                why = HiddenReason.NO_PICKS if needs_picks else HiddenReason.TOO_FEW_TITLES
                hidden_sections.append(HiddenSection(section, why, len(titles)))
                continue
            reason = reasons.get(section, ReasonType.SHARED_CHARACTERS)
            items = [item(title, i, reason) for i, title in enumerate(titles, start=1)]
            sections.append(Section(section, items))
        hero_reason = (
            ReasonType.FAN_FAVORITE
            if hero_strategy is HeroStrategy.TOP_RANKED
            else ReasonType.SHARED_CHARACTERS
        )
        return Page(
            scenario=result.scenario,
            hero=item(hero, 1, hero_reason) if hero else None,
            hero_strategy=hero_strategy,
            sections=sections,
            hidden_sections=hidden_sections,
        )

    def _connection(
        self, title_id: str, picks: list[str], pick_rows: list[int], links: np.ndarray
    ) -> tuple[list[str], list[SharedCharacter]]:
        """(picks connected to the title, characters they share), strongest first.

        Strength is the character's share of the cosine: weight in the title x weight in the
        picks. These are the numbers the content part of the score is made of.
        """
        row = self._row_of[title_id]
        strength = links[row]
        order = np.argsort(-strength, kind="stable")
        sources = [picks[i] for i in order if strength[i] > 0]
        by_character = self._cast[row] * self._cast[pick_rows].sum(axis=0)
        top = np.argsort(-by_character, kind="stable")[:MAX_SHARED_CHARACTERS]
        shared = [
            SharedCharacter(
                id=self._character_ids[c],
                name=self._names[c],
                source_ids=[p for p, r in zip(picks, pick_rows, strict=True) if self._cast[r, c]],
            )
            for c in top
            if by_character[c] > 0
        ]
        return sources, shared


def _choose_hero(
    ranked: list[RankedTitle], unrated: list[SimilarTitle], related: set[str], num_picks: int
) -> tuple[RankedTitle | SimilarTitle | None, HeroStrategy]:
    if num_picks >= MIN_PICKS_FOR_RELATED_HERO:
        for title in ranked:
            if title.title_id in related:
                return title, HeroStrategy.RELATED
    if ranked:
        return ranked[0], HeroStrategy.TOP_RANKED
    if unrated:
        return unrated[0], HeroStrategy.UNRATED
    return None, HeroStrategy.NONE


def _take(titles: list, used: set[str], size: int, keep=lambda title_id: True) -> list:
    """First `size` titles that pass `keep` and are not on the page yet; marks them as used."""
    taken = [t for t in titles if t.title_id not in used and keep(t.title_id)][:size]
    used.update(t.title_id for t in taken)
    return taken
