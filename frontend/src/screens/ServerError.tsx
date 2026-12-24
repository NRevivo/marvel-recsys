import { CenteredState } from '../components/ui/CenteredState'
import { GlassButton } from '../components/ui/GlassButton'
import { Icon } from '../components/ui/Icon'
import { StateMessage } from '../components/ui/StateMessage'

export function ServerError({ onRetry }: { onRetry: () => void }) {
  return (
    <CenteredState>
      <StateMessage
        role="alert"
        visual={
          <span className="flex size-[76px] items-center justify-center rounded-full bg-surface text-white/80">
            <Icon name="cloudAlert" size={34} strokeWidth={1.6} />
          </span>
        }
        title="Can't reach the server"
        body="Your library is safe on this device. Check your connection and try again."
        actions={<GlassButton variant="primary" onClick={onRetry}>Try again</GlassButton>}
        footnote="The server sleeps when nobody uses it. The first request can take up to 30 seconds."
      />
    </CenteredState>
  )
}
