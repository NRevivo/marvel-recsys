import type { Schemas } from '../../api/client'
import { useImageFallback } from '../../hooks/useImageFallback'
import { SectionHeader } from '../ui/SectionHeader'

type CastMember = Schemas['CastMember']

/** Round portraits with the character's name and the actor's. Scrolls when they do not all fit. */
export function CharacterShelf({ cast }: { cast: CastMember[] }) {
  return (
    <section className="flex flex-col gap-1">
      <SectionHeader title="Main characters" className="px-5 md:px-14" />
      <ul className="no-scrollbar m-0 flex list-none gap-3.5 overflow-x-auto px-4 pt-3 pb-1 md:gap-4 md:px-[46px] md:pt-4">
        {cast.map((member) => (
          <li key={member.name} className="flex w-[92px] shrink-0 flex-col items-center text-center md:w-auto md:min-w-[132px] md:flex-1 md:basis-0 md:max-w-[160px]">
            <Portrait member={member} />
            <span className="mt-2.5 text-[13px] leading-tight font-semibold text-balance md:mt-3 md:text-[15px]">{member.name}</span>
            <span className="mt-1 text-[12px] leading-tight text-white/65 md:text-[13px]">{member.actor}</span>
          </li>
        ))}
      </ul>
    </section>
  )
}

/** The names are next to it, so screen readers skip the picture and the initials. */
function Portrait({ member }: { member: CastMember }) {
  const { src, onError } = useImageFallback(member.portraitUrl)
  return (
    <div
      aria-hidden="true"
      className="relative grid size-[84px] place-items-center overflow-hidden rounded-full bg-[#1c1c1e] text-[24px] font-semibold text-white/55 after:absolute after:inset-0 after:rounded-full after:shadow-[inset_0_0_0_1px_rgb(255_255_255/0.14)] md:size-28 md:text-[30px]"
    >
      {src ? <img src={src} alt="" loading="lazy" onError={onError} className="size-full object-cover" /> : initials(member.name)}
    </div>
  )
}

const initials = (name: string) => name.split(/\s+/).map((word) => word[0]).join('').slice(0, 2).toUpperCase()
