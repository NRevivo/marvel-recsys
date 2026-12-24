import { Link, useParams } from 'react-router'
import { Backdrop } from '../../components/film/Backdrop'
import { MobileHeader } from '../../components/layout/MobileHeader'
import { GhostPosters } from '../../components/ui/GhostPosters'
import { LinkButton } from '../../components/ui/LinkButton'
import { StateMessage } from '../../components/ui/StateMessage'
import { useCatalog } from '../../data/CatalogProvider'
import { COLLECTIONS, idsIn, type Collection } from '../../data/library'
import { useLibrary } from '../../data/LibraryProvider'
import { usePageTitle } from '../../hooks/usePageTitle'
import { NotFound } from '../NotFound'
import { CollectionList } from './CollectionList'
import { CollectionTabs } from './CollectionTabs'
import { COLLECTION_TEXT } from './collections'

/** My library: four separate collections, each with its own address and purpose. */
export function LibraryScreen() {
  const { collection } = useParams()
  return isCollection(collection) ? <CollectionPage collection={collection} /> : <NotFound />
}

const isCollection = (name?: string): name is Collection => (COLLECTIONS as readonly string[]).includes(name ?? '')

function CollectionPage({ collection }: { collection: Collection }) {
  const { byId } = useCatalog()
  const { library, isSaved } = useLibrary()
  const text = COLLECTION_TEXT[collection]
  usePageTitle(text.label)

  const filmsIn = (name: Collection) => idsIn(library, name).flatMap((id) => byId.get(id) ?? [])
  const films = filmsIn(collection)
  const counts = Object.fromEntries(COLLECTIONS.map((name) => [name, filmsIn(name).length])) as Record<Collection, number>

  return (
    <>
      <MobileHeader title="My library" variant="page" />
      <Backdrop film={films[0]} />
      <main className="relative mx-auto max-w-[1440px] px-5 pt-4 pb-36 md:px-14 md:pt-24 md:pb-24">
        <div className="flex h-11 items-center justify-between gap-4 pr-16 md:pr-0">
          <h1 className="m-0 text-[28px] leading-tight font-bold tracking-[-0.025em] whitespace-nowrap md:text-[32px]">My library</h1>
          {text.edit && films.length > 0 && (
            <Link to={text.edit.to} state={text.edit.state} className="flex h-11 items-center text-[15px] font-semibold whitespace-nowrap text-white/85 hover:text-white hover:underline">
              {text.edit.label}
            </Link>
          )}
        </div>
        {!isSaved && (
          <p role="alert" className="m-0 mt-3 max-w-[560px] rounded-[14px] bg-surface px-4 py-3 text-[15px] leading-snug">
            This browser doesn't let us save. Your library will be gone when you close the page.
          </p>
        )}
        <div className="mt-3 md:mt-4">
          {films.length > 0 ? (
            <CollectionList key={collection} collection={collection} films={films} counts={counts} />
          ) : (
            <>
              <div className="flex"><CollectionTabs active={collection} counts={counts} /></div>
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
            </>
          )}
        </div>
      </main>
    </>
  )
}
