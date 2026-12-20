import { useState } from 'react'
import { DetailSheet } from '../components/film/DetailSheet'
import { TabBar } from '../components/layout/TabBar'
import { TopNav } from '../components/layout/TopNav'
import type { TabId } from '../components/layout/navigation'
import { filmsById } from '../data/catalog'
import { useForYouFeed } from '../hooks/useForYouFeed'
import type { Film, FilmItem } from '../types'
import { BrowseScreen } from './browse/BrowseScreen'
import { ForYouScreen } from './for-you/ForYouScreen'
import { MyPicksScreen } from './my-picks/MyPicksScreen'
import { ProfileSheet } from './ProfileSheet'

interface MainScreenProps {
  picks: string[]
  liked: string[]
  dismissed: string[]
  onLike: (film: Film) => void
  onDismiss: (film: Film) => void
  onClearDismissed: () => void
  onEditPicks: () => void
  onStartOver: () => void
}

/** The app after onboarding: tabs, the shared detail sheet and the profile sheet. */
export function MainScreen({ picks, liked, dismissed, onLike, onDismiss, onClearDismissed, onEditPicks, onStartOver }: MainScreenProps) {
  const { state, retry } = useForYouFeed(picks)
  const [tab, setTab] = useState<TabId>('for-you')
  const [open, setOpen] = useState<FilmItem | null>(null)
  const [profileOpen, setProfileOpen] = useState(false)
  const [focusSearchKey, setFocusSearchKey] = useState(0)

  const feed = state.status === 'ready' ? state.feed : undefined
  const toFilms = (ids: string[]) => ids.map((id) => filmsById[id]).filter(Boolean)
  const answered = new Set([...liked, ...dismissed])

  const selectTab = (next: TabId) => {
    setTab(next)
    window.scrollTo(0, 0)
  }
  const search = () => {
    selectTab('browse')
    setFocusSearchKey((n) => n + 1)
  }
  /** Opening a plain film shows its recommendation reason when the feed has one. */
  const openFilm = (film: Film) => setOpen(findRecommendation(film) ?? { film })
  const findRecommendation = (film: Film) =>
    feed && [feed.hero, feed.topPick, ...feed.sameStyle, ...feed.somethingDifferent].find((r) => r.film.id === film.id)

  const answer = (handler: (film: Film) => void) => (film: Film) => {
    handler(film)
    setOpen(null)
  }
  const profile = () => setProfileOpen(true)

  return (
    <div className="relative min-h-dvh">
      <TopNav active={tab} onSelect={selectTab} onSearch={search} onProfile={profile} />

      {tab === 'for-you' && (
        <ForYouScreen
          state={state}
          picks={toFilms(picks)}
          answered={answered}
          onRetry={retry}
          onLike={onLike}
          onDismiss={onDismiss}
          onOpen={setOpen}
          onEditPicks={onEditPicks}
          onShowSkipped={onClearDismissed}
          onBrowse={() => selectTab('browse')}
          onProfile={profile}
        />
      )}
      {tab === 'browse' && <BrowseScreen focusSearchKey={focusSearchKey} onOpen={openFilm} onProfile={profile} />}
      {tab === 'my-picks' && (
        <MyPicksScreen
          liked={toFilms(liked)}
          picks={toFilms(picks)}
          onOpen={openFilm}
          onEditPicks={onEditPicks}
          onGoToForYou={() => selectTab('for-you')}
          onProfile={profile}
        />
      )}

      <TabBar active={tab} onSelect={selectTab} onSearch={search} />

      <DetailSheet
        item={open}
        taste={feed?.taste}
        moreLikeThis={feed?.sameStyle.map((r) => r.film) ?? []}
        isLiked={(film) => liked.includes(film.id)}
        onClose={() => setOpen(null)}
        onLike={answer(onLike)}
        onDismiss={answer(onDismiss)}
        onOpen={openFilm}
      />
      <ProfileSheet
        open={profileOpen}
        onClose={() => setProfileOpen(false)}
        picks={toFilms(picks)}
        likedCount={liked.length}
        skippedCount={dismissed.length}
        taste={feed?.taste}
        onEditPicks={onEditPicks}
        onOpenMyPicks={() => selectTab('my-picks')}
        onBringBackSkipped={onClearDismissed}
        onReset={onStartOver}
      />
    </div>
  )
}
