import { CenteredState } from '../components/ui/CenteredState'
import { GhostPosters } from '../components/ui/GhostPosters'
import { LinkButton } from '../components/ui/LinkButton'
import { StateMessage } from '../components/ui/StateMessage'
import { usePageTitle } from '../hooks/usePageTitle'

export function NotFound({ what = 'page' }: { what?: 'page' | 'title' }) {
  usePageTitle('Not found')
  return (
    <CenteredState>
      <StateMessage
        visual={<GhostPosters icon="search" />}
        title={`We don't have this ${what}`}
        body={what === 'title' ? 'It is not one of the Marvel films and series here.' : 'The address may be old or mistyped.'}
        actions={<LinkButton to="/explore">Explore all titles</LinkButton>}
      />
    </CenteredState>
  )
}
