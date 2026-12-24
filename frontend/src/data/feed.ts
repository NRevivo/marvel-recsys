import type { Schemas } from '../api/client'
import type { ForYouFeed, Recommendation, Shelf } from '../types'
import type { Catalog } from './catalog'
import { describe, tasteSummary } from './reasons'

type Page = Schemas['RecommendationsResponse']

/** Titles and order of the page. A shelf the app does not know yet is left out. */
const SHELVES: Record<Schemas['SectionId'], Pick<Shelf, 'title' | 'subtitle'>> = {
  because_you_liked: { title: 'Because of your favorites' },
  explore: { title: 'Explore films and series', subtitle: 'Same characters, not in our ratings yet' },
  fan_favorites: { title: 'Fan favorites', subtitle: 'Films most fans rate high' },
  something_different: { title: 'Something different', subtitle: 'Different characters, still rated high' },
}

/** The API's page in the words and shapes of the screens. Null: nothing is left to recommend. */
export function toFeed(page: Page, picks: string[], catalog: Catalog): ForYouFeed | null {
  if (!page.hero) return null
  const recommend = (item: Schemas['RecommendedTitle']): Recommendation => ({
    film: item.film,
    ...describe(item.explanation, catalog),
    rank: item.hybridRank,
    related: item.explanation.sharedCharacters.length > 0,
  })
  const tone = page.taste.tone ?? 0.5
  const pickedFilms = picks.flatMap((id) => catalog.byId.get(id) ?? [])
  return {
    hero: recommend(page.hero),
    shelves: page.sections
      .filter((section) => section.id in SHELVES)
      .map((section) => {
        const shelf = { id: section.id, ...SHELVES[section.id], items: section.items.map(recommend) }
        return section.id === 'because_you_liked' ? { ...shelf, title: titleOf(section, catalog) ?? shelf.title } : shelf
      }),
    taste: { summary: tasteSummary(pickedFilms, tone, catalog), tone },
  }
}

/** "Because you love X2", only when every title on the shelf is linked to that one pick. */
function titleOf({ items }: Schemas['ShelfSection'], catalog: Catalog): string | undefined {
  const common = items[0]?.explanation.sourceIds.find((id) => items.every((i) => i.explanation.sourceIds.includes(id)))
  const film = common && catalog.byId.get(common)
  return film ? `Because you love ${film.title}` : undefined
}

export interface VisibleFeed {
  hero?: Recommendation
  topPick?: Recommendation
  shelves: Shelf[]
}

/**
 * The page without the titles that are in the visitor's library, shown until the new page arrives.
 *
 * The next hero is chosen by the API's own rule (docs/API.md): the best ranked title that shares a
 * character with a pick, else the best ranked one, else the first without ratings. So the hero
 * does not change a second time when the new page comes. The first personal title is the top pick.
 */
export function withoutAnswered(feed: ForYouFeed, answered: ReadonlySet<string>): VisibleFeed {
  const keep = (r: Recommendation) => !answered.has(r.film.id)
  const left = feed.shelves.flatMap((s) => s.items).filter(keep)
  const rated = left.filter((r) => r.rank !== null).sort((a, b) => a.rank! - b.rank!)
  const hero = keep(feed.hero) ? feed.hero : (rated.find((r) => r.related) ?? rated[0] ?? left[0])

  const personal = feed.shelves.find((s) => s.id === 'because_you_liked')?.items ?? []
  const topPick = personal.find((r) => keep(r) && r !== hero)
  return {
    hero,
    topPick,
    shelves: feed.shelves
      .map((s) => ({ ...s, items: s.items.filter((r) => keep(r) && r !== hero && r !== topPick) }))
      .filter((s) => s.items.length > 0),
  }
}
