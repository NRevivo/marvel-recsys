import { Link } from 'react-router'
import { ListStatus, ListTools } from '../../components/title/ListTools'
import { TitleGrid } from '../../components/title/TitleGrid'
import { Select } from '../../components/ui/Select'
import { useCatalog } from '../../data/CatalogProvider'
import type { Collection } from '../../data/library'
import { useLibrary } from '../../data/LibraryProvider'
import { useListing } from '../../hooks/useListing'
import type { Film } from '../../types'
import { useShell } from '../Shell'
import { CollectionTabs } from './CollectionTabs'
import { COLLECTION_TEXT } from './collections'

interface CollectionListProps {
  collection: Collection
  /** At least one, latest first. */
  films: Film[]
  counts: Record<Collection, number>
}

/** One collection: tabs and tools on one line, a line of facts, and the grid. The same for all four. */
export function CollectionList({ collection, films, counts }: CollectionListProps) {
  const { listing, shown, choose, clear } = useListing(films)
  const { starsOf } = useLibrary()
  const hasRatings = collection === 'watched' || collection === 'favorites'
  const unrated = films.filter((film) => !starsOf(film.id)).length
  const name = COLLECTION_TEXT[collection].label

  // One menu: a kind, or what still has no rating.
  const only = listing.show === 'unrated' ? 'unrated' : (listing.kind ?? 'all')
  const options = [
    { value: 'all', label: 'Films and series' },
    { value: 'film', label: 'Films' },
    { value: 'series', label: 'Series' },
    ...(hasRatings ? [{ value: 'unrated', label: `Not rated yet (${unrated})` }] : []),
  ]

  return (
    <>
      <div className="flex flex-col gap-3 md:flex-row md:flex-wrap md:items-center md:gap-x-5">
        <CollectionTabs active={collection} counts={counts} />
        <ListTools listing={listing} choose={choose} searchLabel={`Search ${name}`} defaultSort="Recently added" hasRatings={hasRatings}>
          <Select
            label="Show"
            value={only}
            options={options}
            isSet={only !== 'all'}
            onChange={(value) => choose({ show: value === 'unrated' ? value : null, kind: value === 'film' || value === 'series' ? value : null })}
          />
        </ListTools>
      </div>
      <ListStatus listing={listing} count={shown.length} onClear={clear}><Facts collection={collection} films={films} unrated={unrated} /></ListStatus>
      {shown.length > 0 ? (
        <TitleGrid films={shown} showsStep={collection === 'watchlist' || collection === 'not-interested'} />
      ) : (
        <div className="mt-14 text-center">
          <h2 className="m-0 text-[20px] font-semibold">{only === 'unrated' && !listing.q ? "You have rated everything here" : `Nothing in ${name} matches`}</h2>
          {listing.q.trim() && (
            <Link to={`/explore?q=${encodeURIComponent(listing.q.trim())}`} className="mt-1 inline-flex h-11 items-center text-[15px] font-semibold underline underline-offset-4">
              Search all of Marvel for “{listing.q.trim()}”
            </Link>
          )}
        </div>
      )}
    </>
  )
}

function Facts({ collection, films, unrated }: { collection: Collection; films: Film[]; unrated: number }) {
  const { titles } = useCatalog()
  const { starsOf } = useLibrary()
  const { neededFavorites } = useShell()
  switch (collection) {
    case 'watchlist':
      return 'Saved until you have seen it.'
    case 'watched': {
      const stars = films.flatMap((film) => starsOf(film.id) ?? [])
      const average = stars.reduce((sum, n) => sum + n, 0) / stars.length
      return [`${films.length} of ${titles.length} seen`, unrated > 0 && `${unrated} not rated`, stars.length > 0 && `average ${average.toFixed(1)}`].filter(Boolean).join(' · ')
    }
    case 'favorites': {
      const left = neededFavorites - films.length
      return left > 0 ? <strong className="text-white">Add {left} more to get personal recommendations.</strong> : 'Your recommendations are built from these.'
    }
    case 'not-interested':
      return 'Kept off your recommendations.'
  }
}
