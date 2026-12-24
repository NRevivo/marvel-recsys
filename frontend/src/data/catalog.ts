import type { Schemas } from '../api/client'
import type { Film } from '../types'

/** Every Marvel title in the project, as the screens need it. */
export interface Catalog {
  /** Films and series, most-voted first. */
  titles: Film[]
  /** Films only. Onboarding picks are films: series have no ratings for the models to use. */
  films: Film[]
  byId: ReadonlyMap<string, Film>
  /** False: nothing here is from TMDB, so its credit must not be shown. */
  usesTmdb: boolean
}

export function toCatalog({ items, usesTmdb }: Schemas['CatalogResponse']): Catalog {
  return {
    titles: items,
    films: items.filter((f) => f.kind === 'film'),
    byId: new Map(items.map((f) => [f.id, f])),
    usesTmdb,
  }
}
