import { useState } from 'react'
import { useStoredState } from './hooks/useStoredState'
import { CatalogGate } from './screens/CatalogGate'
import { ForYouSkeleton } from './screens/for-you/ForYouStates'
import { IntroScreen } from './screens/IntroScreen'
import { MainScreen } from './screens/MainScreen'
import { OnboardingScreen, OnboardingSkeleton } from './screens/onboarding/OnboardingScreen'
import type { Film } from './types'

type Screen = 'intro' | 'onboarding' | 'app'

const MIN_PICKS = 3
/** Previewing a state (?state=...) skips straight to For you with demo picks. */
const isPreview = new URLSearchParams(window.location.search).has('state')
const DEMO_PICKS = ['tt2015381', 'tt0478970', 'tt1431045'] // Guardians, Ant-Man, Deadpool

export default function App() {
  const [storedPicks, setPicks] = useStoredState<string[]>('picks', [])
  const [liked, setLiked] = useStoredState<string[]>('liked', [])
  const [dismissed, setDismissed] = useStoredState<string[]>('dismissed', [])
  const picks = isPreview ? DEMO_PICKS : storedPicks
  // Returning users who already picked go straight to the app.
  const [screen, setScreen] = useState<Screen>(isPreview || picks.length >= MIN_PICKS ? 'app' : 'intro')

  const go = (next: Screen) => {
    setScreen(next)
    window.scrollTo(0, 0)
  }
  const addTo = (set: typeof setLiked) => (film: Film) => set((ids) => [film.id, ...ids.filter((id) => id !== film.id)])

  if (screen === 'intro') return <IntroScreen onStart={() => go('onboarding')} />

  if (screen === 'onboarding') {
    return (
      <CatalogGate loading={<OnboardingSkeleton />}>
        <OnboardingScreen
          picks={picks}
          minPicks={MIN_PICKS}
          onChange={setPicks}
          onBack={() => go(picks.length >= MIN_PICKS ? 'app' : 'intro')}
          onDone={() => go('app')}
        />
      </CatalogGate>
    )
  }

  return (
    <CatalogGate loading={<ForYouSkeleton />}>
      <MainScreen
        picks={picks}
        liked={liked}
        dismissed={dismissed}
        onLike={addTo(setLiked)}
        onDismiss={addTo(setDismissed)}
        onClearDismissed={() => setDismissed([])}
        onEditPicks={() => go('onboarding')}
        onStartOver={() => {
          setPicks([])
          setLiked([])
          setDismissed([])
          go('intro')
        }}
      />
    </CatalogGate>
  )
}
