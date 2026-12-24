import { Icon, type IconName } from './Icon'

/** Three empty frames: the place where posters will be. For empty collections. */
export function GhostPosters({ icon }: { icon: IconName }) {
  const frame = 'absolute rounded-[12px] shadow-[inset_0_0_0_1.5px_rgb(255_255_255/0.22)] bg-[linear-gradient(160deg,rgb(255_255_255/0.1),rgb(255_255_255/0.02))]'
  return (
    <div aria-hidden="true" className="relative h-[132px] w-[196px]">
      <span className={`${frame} top-4 left-1 h-[99px] w-[66px] -rotate-9`} />
      <span className={`${frame} top-4 right-1 h-[99px] w-[66px] rotate-9`} />
      <span className={`${frame} top-0 left-[56px] flex h-[126px] w-[84px] items-center justify-center bg-[#17171a]! text-white/85 shadow-[inset_0_0_0_1.5px_rgb(255_255_255/0.35),0_18px_40px_rgb(0_0_0/0.7)]!`}>
        <Icon name={icon} size={30} strokeWidth={1.7} />
      </span>
    </div>
  )
}
