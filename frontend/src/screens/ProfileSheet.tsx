import { useState } from 'react'
import { GlassButton } from '../components/ui/GlassButton'
import { ListGroup, ListRow } from '../components/ui/ListGroup'
import { PosterStack } from '../components/ui/PosterStack'
import { Sheet, SheetGrabber } from '../components/ui/Sheet'
import { ToneMeter } from '../components/ui/ToneMeter'
import { useCatalog } from '../data/CatalogProvider'
import type { Film, Taste } from '../types'

interface ProfileSheetProps {
  open: boolean
  onClose: () => void
  picks: Film[]
  likedCount: number
  skippedCount: number
  /** Missing until the first feed loads. */
  taste?: Taste
  onEditPicks: () => void
  onOpenMyPicks: () => void
  onBringBackSkipped: () => void
  onReset: () => void
}

const count = (n: number, word: string) => `${n} ${word}${n === 1 ? '' : 's'}`

/** Profile: what the app knows about your taste, and the controls that change it. */
export function ProfileSheet(props: ProfileSheetProps) {
  const { open, onClose, picks, likedCount, skippedCount, taste, onEditPicks, onOpenMyPicks, onBringBackSkipped, onReset } = props
  const { titles, films, usesTmdb } = useCatalog()
  const [confirmReset, setConfirmReset] = useState(false)

  const close = () => {
    setConfirmReset(false)
    onClose()
  }
  const then = (action: () => void) => () => {
    close()
    action()
  }

  return (
    <Sheet open={open} onClose={close} label="Profile" desktopWidth="sm">
      <div className="flex flex-col gap-7 px-5 pt-6 pb-10">
        <SheetGrabber />
        <div className="flex items-center justify-between pt-2">
          <h2 className="m-0 text-[28px] font-bold tracking-[-0.02em]">Profile</h2>
          <GlassButton icon="close" aria-label="Close" size="sm" className="size-11!" onClick={close} />
        </div>

        <section aria-label="Your taste" className="flex flex-col gap-5 rounded-[20px] bg-surface p-5">
          <div className="flex items-center gap-4">
            <PosterStack films={picks.slice(0, 3)} size={40} />
            <div className="flex min-w-0 flex-col gap-0.5">
              <span className="text-[13px] text-white/55">Your taste</span>
              <span className="text-[19px] leading-tight font-semibold tracking-[-0.01em]">
                {taste?.summary ?? 'Still learning'}
              </span>
            </div>
          </div>
          {taste && <ToneMeter markers={[{ value: taste.tone, label: 'You' }]} />}
        </section>

        <ListGroup title="Your films" footer="Your starting picks shape everything on For you. Films you answer don't come back.">
          <ListRow label="Starting picks" value={String(picks.length)} onClick={then(onEditPicks)} />
          <ListRow label="You're in" value={String(likedCount)} onClick={then(onOpenMyPicks)} />
          <ListRow
            label="Bring back skipped films"
            value={skippedCount ? count(skippedCount, 'film') : 'None'}
            onClick={then(onBringBackSkipped)}
            disabled={skippedCount === 0}
          />
        </ListGroup>

        <ListGroup
          title="Data"
          footer={[
            'Everything you pick and answer is saved on this device only.',
            usesTmdb && 'This product uses the TMDB API but is not endorsed or certified by TMDB.',
            'Information courtesy of IMDb (https://www.imdb.com). Used with permission.',
          ].filter(Boolean).join(' ')}
        >
          <ListRow label="Ratings" value="MovieLens 32M" />
          {usesTmdb && <ListRow label="Posters and backdrops" value="TMDB" />}
          <ListRow label="Genres" value="IMDb" />
          <ListRow label="Films in catalog" value={String(films.length)} />
          <ListRow label="Series in catalog" value={String(titles.length - films.length)} />
        </ListGroup>

        {confirmReset ? (
          <ListGroup footer="Clears your starting picks, the films you're in for and the ones you skipped. This can't be undone.">
            <ListRow label="Reset everything" kind="destructive" onClick={then(onReset)} />
            <ListRow label="Cancel" kind="action" onClick={() => setConfirmReset(false)} />
          </ListGroup>
        ) : (
          <ListGroup>
            <ListRow label="Reset everything" kind="destructive" onClick={() => setConfirmReset(true)} />
          </ListGroup>
        )}
      </div>
    </Sheet>
  )
}
