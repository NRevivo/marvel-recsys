import type { IconName } from '../ui/Icon'

export interface NavItem {
  to: string
  label: string
  icon: IconName
}

/** Single source for the tabs, shared by the mobile tab bar and the desktop top nav. */
export const NAV_ITEMS: NavItem[] = [
  { to: '/', label: 'For you', icon: 'link' },
  { to: '/explore', label: 'Explore', icon: 'compass' },
  { to: '/library', label: 'My library', icon: 'shelf' },
]

/** Given to /explore as navigation state: put the cursor in the search field. */
export const FOCUS_SEARCH = { focusSearch: true }
/** Given to pages with their own "done": going back is right, because we came from inside the app. */
export const FROM_APP = { fromApp: true }
