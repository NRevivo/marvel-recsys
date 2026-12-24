import type { ReactNode } from 'react'
import { createBrowserRouter, Navigate, Outlet, ScrollRestoration, type RouteObject } from 'react-router'
import { QuickPanelProvider } from './components/title/QuickPanel'
import { UndoNotice } from './components/ui/UndoNotice'
import { CatalogGate } from './screens/CatalogGate'
import { ExploreScreen } from './screens/explore/ExploreScreen'
import { ForYouScreen } from './screens/for-you/ForYouScreen'
import { ForYouSkeleton } from './screens/for-you/ForYouStates'
import { LibraryScreen } from './screens/library/LibraryScreen'
import { NotFound } from './screens/NotFound'
import { FavoritesPicker, PickerSkeleton, WatchedPicker } from './screens/picker/PickerScreen'
import { ProfileScreen } from './screens/ProfileScreen'
import { Shell } from './screens/Shell'
import { TitleScreen } from './screens/title/TitleScreen'
import { WelcomeScreen } from './screens/WelcomeScreen'

const picker = (screen: ReactNode) => <CatalogGate loading={<PickerSkeleton />}>{screen}</CatalogGate>

function Root() {
  return (
    <QuickPanelProvider>
      <Outlet />
      <UndoNotice />
      <ScrollRestoration getKey={scrollKey} />
    </QuickPanelProvider>
  )
}

// Every page opened from outside gets the key 'default', so it would inherit another page's scroll.
function scrollKey({ key, pathname }: { key: string; pathname: string }) {
  return key === 'default' ? pathname : key
}

/** Every address of the app. */
export const routes: RouteObject[] = [
  {
    element: <Root />,
    children: [
      { path: '/welcome', element: <WelcomeScreen /> },
      { path: '/favorites/edit', element: picker(<FavoritesPicker />) },
      { path: '/watched/edit', element: picker(<WatchedPicker />) },
      {
        element: <CatalogGate loading={<ForYouSkeleton />}><Shell /></CatalogGate>,
        children: [
          { path: '/', element: <ForYouScreen /> },
          { path: '/explore', element: <ExploreScreen /> },
          { path: '/library', element: <Navigate to="/library/watchlist" replace /> },
          { path: '/library/:collection', element: <LibraryScreen /> },
          { path: '/title/:id', element: <TitleScreen /> },
          { path: '/profile', element: <ProfileScreen /> },
          { path: '*', element: <NotFound /> },
        ],
      },
    ],
  },
]

export const createRouter = () => createBrowserRouter(routes)
