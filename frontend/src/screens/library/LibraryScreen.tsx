import { Link, useParams } from 'react-router'
import { MobileHeader } from '../../components/layout/MobileHeader'
import { FROM_APP } from '../../components/layout/navigation'
import { GhostPosters } from '../../components/ui/GhostPosters'
import { LinkButton } from '../../components/ui/LinkButton'
import { StateMessage } from '../../components/ui/StateMessage'
import { useCatalog } from '../../data/CatalogProvider'
import { COLLECTIONS, idsIn, type Collection } from '../../data/library'
import { useLibrary } from '../../data/LibraryProvider'
import { usePageTitle } from '../../hooks/usePageTitle'
import type { Film } from '../../types'
import { NotFound } from '../NotFound'
import { Backdrop } from './Backdrop'
import { CollectionTabs } from './CollectionTabs'
import { COLLECTION_TEXT } from './collections'
import { FavoritesView, NotInterestedView, WatchedView, WatchlistView } from './views'

/** My library: four separate collections, each with its own address, order and purpose. */
export function LibraryScreen() {
  const { collection } = useParams()
  return isCollection(collection) ? <CollectionPage collection={collection} /> : <NotFound />
}

const isCollection = (name?: string): name is Collection => (COLLECTIONS as readonly string[]).includes(name ?? '')

const VIEWS: Record<Collection, (props: { films: Film[] }) => React.JSX.Element> = {
  watchlist: WatchlistView,
  watched: WatchedView,
  favorites: FavoritesView,
  'not-interested': NotInterestedView,
}

function CollectionPage({ collection }: { collection: Collection }) {
  const { byId } = useCatalog()
  const { library, isSaved } = useLibrary()
  const text = COLLECTION_TEXT[collection]
  usePageTitle(text.label)

  const filmsIn = (name: Collection) => idsIn(library, name).flatMap((id) => byId.get(id) ?? [])
  const films = filmsIn(collection)
  const counts = Object.fromEntries(COLLECTIONS.map((name) => [name, filmsIn(name).length])) as Record<Collection, number>
  const View = VIEWS[collection]
  const edit = { watched: '/watched/edit', favorites: '/favorites/edit' }[collection as string]

  return (
    <>
      <MobileHeader title="My library" variant="page" />
      <Backdrop film={films[0]} />
      <main className="relative mx-auto max-w-[1440px] pt-[76px] pb-36 md:pt-32 md:pb-24">
        <h1 className="m-0 px-5 text-[15px] font-semibold text-white/70 md:px-14 md:text-[17px]">My library</h1>
        <CollectionTabs active={collection} counts={counts} />

        <div className="px-5 md:px-14">
          {!isSaved && (
            <p role="alert" className="m-0 mt-4 max-w-[560px] rounded-[14px] bg-surface px-4 py-3 text-[15px] leading-snug">
              This browser doesn't let us save. Your library will be gone when you close the page.
            </p>
          )}
          {films.length > 0 ? (
            <>
              <div className="mt-2 mb-7 flex flex-wrap items-center justify-between gap-x-6 gap-y-1 md:mb-9">
                <p className="m-0 max-w-[560px] text-[15px] leading-snug text-white/70 md:text-[17px]">{text.about}</p>
                {edit && (
                  <Link to={edit} state={FROM_APP} className="flex h-11 items-center text-[15px] font-semibold text-white hover:underline">
                    {collection === 'favorites' ? 'Edit favorites' : 'Mark more titles'}
                  </Link>
                )}
              </div>
              <View films={films} />
            </>
          ) : (
            <div className="mt-14 md:mt-20">
              <StateMessage
                headingLevel="h2"
                visual={<GhostPosters icon={text.empty.icon} />}
                title={text.empty.title}
                body={text.empty.body}
                actions={text.empty.actions.map(({ label, ...link }, i) =>
                  i === 0 ? (
                    <LinkButton key={label} {...link}>{label}</LinkButton>
                  ) : (
                    <Link key={label} {...link} className="flex h-11 items-center text-[15px] font-medium text-white/70 hover:text-white">{label}</Link>
                  ),
                )}
              />
            </div>
          )}
        </div>
      </main>
    </>
  )
}
