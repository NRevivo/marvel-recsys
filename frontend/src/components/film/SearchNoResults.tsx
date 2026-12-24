import { Chip } from '../ui/Chip'
import { Icon } from '../ui/Icon'
import { StateMessage } from '../ui/StateMessage'

/** Each one must match a title in the catalog, or the suggestion leads to another empty result. */
const SUGGESTIONS = ['Spider-Man', 'Black Panther', 'Thor', 'Iron Man', 'Guardians']

interface SearchNoResultsProps {
  query: string
  onSuggest: (query: string) => void
}

/** Shared by the picker and Explore when a search finds nothing. */
export function SearchNoResults({ query, onSuggest }: SearchNoResultsProps) {
  return (
    <div className="mt-20 flex flex-col items-center gap-8">
      <StateMessage
        headingLevel="h2"
        visual={<Icon name="search" size={44} strokeWidth={1.6} className="text-white/45" />}
        title={`No Marvel titles match “${query.trim()}”`}
        body="Check the spelling, or try a shorter part of the title."
      />
      <div className="flex flex-col items-center gap-3">
        <span className="text-[13px] text-white/50">Try one of these</span>
        <div className="flex flex-wrap justify-center gap-2">
          {SUGGESTIONS.map((s) => (
            <Chip key={s} onClick={() => onSuggest(s)}>{s}</Chip>
          ))}
        </div>
      </div>
    </div>
  )
}
