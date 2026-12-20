import type { IconName } from '../ui/Icon'

export type TabId = 'for-you' | 'browse' | 'my-picks'

export interface NavItem {
  id: TabId
  label: string
  icon: IconName
}

/** Single source for the tabs, shared by the mobile tab bar and the desktop top nav. */
export const NAV_ITEMS: NavItem[] = [
  { id: 'for-you', label: 'For you', icon: 'play' },
  { id: 'browse', label: 'Browse', icon: 'grid' },
  { id: 'my-picks', label: 'My picks', icon: 'heart' },
]
