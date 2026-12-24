import { useState } from 'react'
import { useNavigate } from 'react-router'
import { BackButton } from '../components/layout/BackButton'
import { FROM_APP } from '../components/layout/navigation'
import { ListGroup, ListRow } from '../components/ui/ListGroup'
import { PageTitle } from '../components/ui/PageTitle'
import { useCatalog } from '../data/CatalogProvider'
import { COLLECTIONS, idsIn } from '../data/library'
import { useLibrary } from '../data/LibraryProvider'
import { usePageTitle } from '../hooks/usePageTitle'
import { COLLECTION_TEXT } from './library/collections'
import { setWelcomeDone } from './welcome'

/** What the app knows about you, the ways to change it, and where its data comes from. */
export function ProfileScreen() {
  usePageTitle('Profile')
  const navigate = useNavigate()
  const { library, clear } = useLibrary()
  const { titles, films, byId, usesTmdb } = useCatalog()
  const [isConfirming, setIsConfirming] = useState(false)
  const count = (name: (typeof COLLECTIONS)[number]) => idsIn(library, name).filter((id) => byId.has(id)).length

  const reset = () => {
    setWelcomeDone(false)
    clear()
    navigate('/welcome')
  }

  return (
    <main className="mx-auto flex max-w-[680px] flex-col gap-8 px-5 pt-4 pb-16 md:pt-28 md:pb-24">
      <BackButton fallback="/" />
      <PageTitle title="Profile" />

      <ListGroup title="My library" footer="Saved in this browser only. Clearing its data also clears your library.">
        {COLLECTIONS.map((name) => (
          <ListRow key={name} label={COLLECTION_TEXT[name].label} value={String(count(name))} onClick={() => navigate(`/library/${name}`)} />
        ))}
      </ListGroup>

      <ListGroup title="Recommendations" footer="They are built from your favorites, and leave out everything in your library.">
        <ListRow label="Edit favorites" onClick={() => navigate('/favorites/edit', { state: FROM_APP })} />
        <ListRow label="Mark what I've seen" onClick={() => navigate('/watched/edit', { state: FROM_APP })} />
      </ListGroup>

      <ListGroup
        title="Data"
        footer={[
          usesTmdb && 'This product uses the TMDB API but is not endorsed or certified by TMDB.',
          'Information courtesy of IMDb (https://www.imdb.com). Used with permission.',
        ].filter(Boolean).join(' ')}
      >
        <ListRow label="Ratings" value="MovieLens 32M" />
        {usesTmdb && <ListRow label="Posters and backdrops" value="TMDB" />}
        <ListRow label="Genres" value="IMDb" />
        <ListRow label="Titles" value={`${films.length} films, ${titles.length - films.length} series`} />
      </ListGroup>

      {isConfirming ? (
        <ListGroup footer="Empties all four collections and starts over.">
          <ListRow label="Clear my library" kind="destructive" onClick={reset} />
          <ListRow label="Cancel" kind="action" onClick={() => setIsConfirming(false)} />
        </ListGroup>
      ) : (
        <ListGroup>
          <ListRow label="Clear my library" kind="destructive" onClick={() => setIsConfirming(true)} />
        </ListGroup>
      )}
    </main>
  )
}
