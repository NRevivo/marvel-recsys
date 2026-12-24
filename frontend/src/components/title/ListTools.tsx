import type { ReactNode } from 'react'
import { isFiltered, type Listing, type Sort } from '../../data/listing'
import { SearchField } from '../ui/SearchField'
import { Select } from '../ui/Select'

const SORT_LABEL: Record<Exclude<Sort, 'default'>, string> = {
  newest: 'Newest first', oldest: 'Oldest first', title: 'A to Z', 'rating-high': 'Highest rated', 'rating-low': 'Lowest rated',
}

interface ListToolsProps {
  listing: Listing
  choose: (change: Record<string, string | null>) => void
  searchLabel: string
  /** The name of the order the list comes in. */
  defaultSort: string
  /** The list has ratings to sort by. */
  hasRatings?: boolean
  /** The filters of this list. */
  children: ReactNode
}

/** Search, filters and order above a grid. On a phone the search has a line of its own. */
export function ListTools({ listing, choose, searchLabel, defaultSort, hasRatings = false, children }: ListToolsProps) {
  const sorts: { value: Sort; label: string }[] = [
    { value: 'default', label: defaultSort },
    ...(['newest', 'oldest', 'title'] as const).map((value) => ({ value, label: SORT_LABEL[value] })),
    ...(hasRatings ? (['rating-high', 'rating-low'] as const).map((value) => ({ value, label: SORT_LABEL[value] })) : []),
  ]
  return (
    <div role="search" className="flex min-w-0 flex-col gap-2.5 md:flex-1 md:basis-[540px] md:flex-row md:flex-wrap">
      <div className="min-w-0 md:flex-1 md:basis-[180px]">
        <SearchField label={searchLabel} placeholder={searchLabel} value={listing.q} onChange={(q) => choose({ q })} />
      </div>
      <div className="no-scrollbar -mx-5 flex gap-2 overflow-x-auto px-5 py-1 md:mx-0 md:overflow-visible md:p-0">
        {children}
        <Select label="Sort by" value={listing.sort} options={sorts} isSet={listing.sort !== 'default'} onChange={(sort) => choose({ sort: sort === 'default' ? null : sort })} />
      </div>
    </div>
  )
}

/** The line right above the grid: what is in the list, or how much of it the filters left. */
export function ListStatus({ listing, count, onClear, children }: { listing: Listing; count: number; onClear: () => void; children: ReactNode }) {
  const filtered = isFiltered(listing)
  const q = listing.q.trim()
  return (
    <div className="flex min-h-11 items-center justify-between gap-4 text-[14px] leading-snug text-white/65">
      <p role="status" className="m-0 min-w-0">
        {filtered ? `${count} ${count === 1 ? 'title' : 'titles'}${q ? ` for “${q}”` : ''}` : children}
      </p>
      {filtered && (
        <button type="button" onClick={onClear} className="h-11 shrink-0 font-semibold text-white hover:underline">Show all</button>
      )}
    </div>
  )
}
