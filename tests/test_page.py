"""The rules of the "For you" page (src/recsys/serving/page.py)."""

import pytest
from serving_world import RATED, TITLES, ids, make_artifact, title_id

from recsys.serving.page import (
    HeroStrategy,
    HiddenReason,
    PageBuilder,
    ReasonType,
    ScoringStrategy,
    SectionId,
    character_id,
)
from recsys.serving.scorer import HybridScorer

PICKS = [ids(0, 2, 4), ids(0, 1, 3), ids(0, 2, 13), ids(12, 13, 14), ids(0), ids(17), []]


@pytest.fixture(scope="module")
def builder():
    return PageBuilder(HybridScorer(make_artifact()))


def shown(page) -> list:
    return [page.hero, *(item for section in page.sections for item in section.items)]


def section(page, section_id):
    return next(s.items for s in page.sections if s.id is section_id)


@pytest.mark.parametrize("picks", PICKS)
@pytest.mark.parametrize("size", [1, 3, 5, 10])
def test_no_title_twice_and_no_pick_or_hidden_title(builder, picks, size):
    page = builder.build(picks, hidden=ids(5), size=size)
    titles = [item.title_id for item in shown(page)]
    assert len(titles) == len(set(titles))
    assert not set(titles) & {*picks, title_id(5)}
    assert all(len(s.items) <= size for s in page.sections)


@pytest.mark.parametrize("picks", PICKS)
def test_the_hybrid_ranking_is_the_scorers_and_every_shelf_keeps_its_order(builder, picks):
    ranked = builder.scorer.recommend(picks, k=TITLES).ranked
    rank = {title.title_id: (i, title.score) for i, title in enumerate(ranked, start=1)}
    page = builder.build(picks, size=5)
    for item in shown(page):
        if item.hybrid_rank is not None:
            assert (item.hybrid_rank, item.score) == rank[item.title_id]
    for s in page.sections:
        assert [i.position for i in s.items] == list(range(1, len(s.items) + 1))
        if s.id is not SectionId.EXPLORE:
            ranks = [i.hybrid_rank for i in s.items]
            assert ranks == sorted(ranks)


def test_fan_favorites_is_the_head_of_the_ranking_without_the_hero(builder):
    page = builder.build(ids(1, 3, 5), size=4)
    ranks = [i.hybrid_rank for i in section(page, SectionId.FAN_FAVORITES)]
    assert ranks == [r for r in range(1, 6) if r != page.hero.hybrid_rank][:4]


def test_the_page_is_the_same_every_time(builder):
    assert builder.build(ids(0, 1, 13)) == builder.build(ids(0, 1, 13))


def test_shelves_keep_their_promise(builder):
    page = builder.build(ids(0), size=2)  # everything related is even
    rows = {s.id: [int(item.title_id[2:]) for item in s.items] for s in page.sections}
    assert set(rows) == set(SectionId)
    assert all(row % 2 == 0 and row < RATED for row in rows[SectionId.BECAUSE_YOU_LIKED])
    assert all(row % 2 == 1 and row < RATED for row in rows[SectionId.SOMETHING_DIFFERENT])
    assert all(row in (12, 14, 16) for row in rows[SectionId.EXPLORE])
    assert all(i.hybrid_rank is None and i.parts == {} for i in section(page, SectionId.EXPLORE))


# ------------------------------------------------------------------------------------ hero
def test_hero_with_three_picks_is_the_best_related_title(builder):
    page = builder.build(ids(1, 3, 5))
    ranked = builder.scorer.recommend(ids(1, 3, 5), k=TITLES).ranked
    best = next(t for t in ranked if int(t.title_id[2:]) % 2 == 1)
    assert page.hero.title_id == best.title_id
    assert page.hero_strategy is HeroStrategy.RELATED
    assert page.hero.explanation.reason is ReasonType.SHARED_CHARACTERS


@pytest.mark.parametrize("picks", [[], ids(0), ids(0, 1), ids(0, 0, 0, 1), ids(17)])
def test_hero_with_fewer_picks_is_the_top_of_the_ranking(builder, picks):
    page = builder.build(picks)
    assert page.hero_strategy is HeroStrategy.TOP_RANKED and page.hero.hybrid_rank == 1


def test_hero_when_nothing_related_is_rated(builder):
    # Every even rated film is picked or hidden: rule 1 finds nothing, rule 2 takes over.
    page = builder.build(ids(0, 2, 4), hidden=ids(6, 8, 10))
    assert page.hero_strategy is HeroStrategy.TOP_RANKED
    assert page.hero.explanation.shared_characters == []


def test_hero_falls_back_to_unrated_titles_and_then_to_nothing(builder):
    page = builder.build(ids(0, 1, 2), hidden=ids(*range(3, RATED)))
    assert page.hero_strategy is HeroStrategy.UNRATED and page.hero.hybrid_rank is None
    page = builder.build(ids(*range(TITLES)))
    assert (page.hero, page.hero_strategy, page.sections) == (None, HeroStrategy.NONE, [])
    assert len(page.hidden_sections) == 4


# --------------------------------------------------------------------------- empty shelves
def test_no_picks_leaves_only_fan_favorites(builder):
    page = builder.build([])
    assert [s.id for s in page.sections] == [SectionId.FAN_FAVORITES]
    assert {h.reason for h in page.hidden_sections} == {HiddenReason.NO_PICKS}
    item = page.sections[0].items[0]
    assert item.explanation.strategy is ScoringStrategy.BIAS
    assert item.explanation.source_ids == []


def test_a_pick_related_to_nothing_hides_the_related_shelves(builder):
    page = builder.build(ids(17))
    hidden = {h.id: (h.reason, h.available) for h in page.hidden_sections}
    assert hidden == {
        SectionId.BECAUSE_YOU_LIKED: (HiddenReason.TOO_FEW_TITLES, 0),
        SectionId.EXPLORE: (HiddenReason.TOO_FEW_TITLES, 0),
    }


def test_a_shelf_with_two_titles_is_hidden_and_says_so(builder):
    page = builder.build(ids(0, 2, 14))  # leaves 12 and 16 as unrated even titles
    hidden = {h.id: h.available for h in page.hidden_sections}
    assert hidden[SectionId.EXPLORE] == 2


# ---------------------------------------------------------------------------- explanations
def test_explanations_name_the_picks_and_characters_really_shared(builder):
    page = builder.build(ids(1, 2, 12), size=5)
    for item in shown(page):
        row = int(item.title_id[2:])
        why = item.explanation
        assert set(why.source_ids) == set(ids(1) if row % 2 else ids(2, 12))
        names = {c.name for c in why.shared_characters}
        assert ("Odd" if row % 2 else "Even") in names
        for character in why.shared_characters:
            assert set(character.source_ids) <= set(why.source_ids)
        strategy = ScoringStrategy.HYBRID if row < RATED else ScoringStrategy.CONTENT_SIMILARITY
        assert why.strategy is strategy


def test_only_unrated_picks_are_reported_as_the_fallback_strategy(builder):
    page = builder.build(ids(12, 13, 14))
    assert page.hero.explanation.strategy is ScoringStrategy.BIAS_CONTENT
    assert set(page.hero.parts) == {"bias", "content"}


def test_character_ids_are_url_safe():
    assert character_id("Tony Stark") == "tony-stark"
    assert character_id("  M'Baku (Élite) ") == "m-baku-elite"
