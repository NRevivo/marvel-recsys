import type { ForYouFeed, Recommendation } from '../types'
import { filmsById } from './catalog'

/**
 * Data access for the UI. Today it returns a fixed mock feed so the screens
 * can be built and reviewed. At milestone 9 this is the only file that changes:
 * replace the body of `fetchForYou` with a call to the FastAPI service.
 * No ranking happens here on purpose: recommendations come from the models.
 */

const rec = (id: string, reason: string, explanation?: string): Recommendation => ({
  film: filmsById[id],
  reason,
  explanation,
})

const MOCK_FEED: ForYouFeed = {
  hero: rec('iron-man', 'Because you picked Guardians of the Galaxy',
    'You picked Guardians of the Galaxy and Ant-Man. Fans who loved both rated this one high.'),
  topPick: rec('thor-ragnarok', 'Same humor as Guardians',
    'Same humor as Guardians. People who loved Guardians rated this one high too.'),
  sameStyle: [
    rec('thor-ragnarok', 'Same humor as Guardians'),
    rec('spider-man-homecoming', 'Because you liked Ant-Man'),
    rec('deadpool', 'Quick and funny'),
    rec('gotg-2', 'Because you picked Guardians of the Galaxy'),
    rec('iron-man-3', 'Same light tone'),
    rec('ant-man-wasp', 'Because you picked Ant-Man'),
    rec('captain-marvel', 'Action first'),
  ],
  somethingDifferent: [
    rec('logan', 'Darker, still a lot of action'),
    rec('winter-soldier', 'A spy thriller with your kind of pace'),
    rec('black-panther', 'More drama, same scale'),
    rec('eternals', 'Something slower'),
    rec('infinity-war', 'Bigger stakes'),
    rec('civil-war', 'Darker, still a team film'),
  ],
  taste: { summary: 'Funny, quick, action first', tone: 0.28 },
}

/** Lets you preview every screen state: add ?state=loading|error|empty to the URL. */
function previewState(): string | null {
  return new URLSearchParams(window.location.search).get('state')
}

export async function fetchForYou(picks: string[]): Promise<ForYouFeed | null> {
  void picks // sent to the API once it exists
  const forced = previewState()
  await new Promise((resolve) => setTimeout(resolve, forced === 'loading' ? 1e9 : 700))
  if (forced === 'error') throw new Error('Server unreachable')
  if (forced === 'empty') return null
  return MOCK_FEED
}
