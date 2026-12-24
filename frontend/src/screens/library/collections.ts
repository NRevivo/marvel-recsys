import { FROM_APP } from '../../components/layout/navigation'
import type { IconName } from '../../components/ui/Icon'
import type { Collection } from '../../data/library'

interface CollectionText {
  label: string
  /** The other way to fill it, next to the page's title. */
  edit?: { label: string; to: string; state?: object }
  empty: {
    icon: IconName
    title: string
    body: string
    /** The step that fills this collection, then another way. */
    actions: { label: string; to: string; state?: object }[]
  }
}

export const COLLECTION_TEXT: Record<Collection, CollectionText> = {
  watchlist: {
    label: 'Watchlist',
    edit: { label: 'Find titles', to: '/explore' },
    empty: {
      icon: 'bookmark',
      title: 'Nothing waiting yet',
      body: 'Save a film or series and it stays here until you have seen it.',
      actions: [{ label: 'See my recommendations', to: '/' }, { label: 'Explore everything', to: '/explore' }],
    },
  },
  watched: {
    label: 'Watched',
    edit: { label: 'Mark more titles', to: '/watched/edit', state: FROM_APP },
    empty: {
      icon: 'check',
      title: 'What have you already seen?',
      body: 'Mark it once, and your recommendations are only titles that are new to you.',
      actions: [{ label: "Mark what I've seen", to: '/watched/edit', state: FROM_APP }],
    },
  },
  favorites: {
    label: 'Favorites',
    edit: { label: 'Edit favorites', to: '/favorites/edit', state: FROM_APP },
    empty: {
      icon: 'heart',
      title: 'Your favorites lead the way',
      body: 'Choose 3 films you love. They are what your recommendations are built on.',
      actions: [{ label: 'Choose favorites', to: '/favorites/edit', state: FROM_APP }],
    },
  },
  'not-interested': {
    label: 'Not interested',
    empty: {
      icon: 'hide',
      title: 'Nothing turned down',
      body: 'Say "Not interested" to a recommendation and it moves here, in case you change your mind.',
      actions: [{ label: 'See my recommendations', to: '/' }],
    },
  },
}
