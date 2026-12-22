import type { ForYouFeed, Recommendation } from '../types'
import { filmsById } from './catalog'

/**
 * Data access for the UI. Today it returns a fixed mock feed so the screens
 * can be built and reviewed. At milestone 9 this is the only file that changes:
 * replace the body of `fetchForYou` with a call to the FastAPI service.
 * No ranking happens here on purpose: recommendations come from the models.
 * Film ids are IMDb ids from the real catalog (app_catalog.json).
 */

const rec = (id: string, reason: string, explanation?: string): Recommendation => {
  const film = filmsById[id]
  if (!film) throw new Error(`Mock feed names ${id}, which is not in the catalog`)
  return { film, reason, explanation }
}

const MOCK_FEED: ForYouFeed = {
  hero: rec('tt0371746', 'Because you picked Guardians of the Galaxy',
    'You picked Guardians of the Galaxy and Ant-Man. Fans who loved both rated this one high.'),
  topPick: rec('tt3501632', 'Same humor as Guardians',
    'Same humor as Guardians. People who loved Guardians rated this one high too.'),
  sameStyle: [
    rec('tt3501632', 'Same humor as Guardians'),
    rec('tt2250912', 'Because you liked Ant-Man'),
    rec('tt1431045', 'Quick and funny'),
    rec('tt3896198', 'Because you picked Guardians of the Galaxy'),
    rec('tt1300854', 'Same light tone'),
    rec('tt5095030', 'Because you picked Ant-Man'),
    rec('tt4154664', 'Action first'),
  ],
  somethingDifferent: [
    rec('tt3315342', 'Darker, still a lot of action'),
    rec('tt1843866', 'A spy thriller with your kind of pace'),
    rec('tt1825683', 'More drama, same scale'),
    rec('tt9032400', 'Something slower'),
    rec('tt4154756', 'Bigger stakes'),
    rec('tt3498820', 'Darker, still a team film'),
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
