import { spanFrame } from '@/lib/spanFrame'
import { Link } from 'react-router-dom'
import { Play } from 'lucide-react'
import type { KeyFrame, SearchHit } from '@/api/types'
import { mediaTitle } from '@/lib/mediaTitle'
import { cn, fmtTime } from '@/lib/utils'

export function ResultCard({ hit, index, active, onPlay, showVideo = true, frames, featured = false, thumbnailAt }: {
  hit: SearchHit
  index: number
  active?: boolean
  onPlay: (hit: SearchHit) => void
  showVideo?: boolean
  frames?: KeyFrame[]
  featured?: boolean
  thumbnailAt?: number
}) {
  const thumbnail = spanFrame(hit, frames, thumbnailAt)?.url || hit.keyframe_url || hit.video.poster_url
  const title = mediaTitle(hit.video.title)
  const time = `${fmtTime(hit.start_s)}–${fmtTime(hit.end_s)}`

  return (
    <article className={cn(
      'group rounded-lg bg-bg-card ring-1 ring-border',
      featured ? 'overflow-hidden' : 'flex items-center gap-3 p-2.5',
      active && 'ring-2 ring-accent',
    )}>
      <button onClick={() => onPlay(hit)} aria-label={`Play ${title} from ${fmtTime(hit.start_s)}`}
        aria-pressed={active}
        className={cn('relative block overflow-hidden bg-black text-left', featured ? 'w-full' : 'w-[47%] max-w-52 shrink-0 rounded-md')}>
        <span className="block aspect-video">
          {thumbnail && <img src={thumbnail} alt="" className="h-full w-full object-cover" loading={featured ? 'eager' : 'lazy'} />}
        </span>
        <span className="absolute inset-x-2 bottom-2 flex items-center justify-between gap-1">
          <span className="grid size-7 place-items-center rounded-full bg-black/80 text-white group-hover:bg-accent">
            <Play size={12} fill="currentColor" />
          </span>
          <span className="rounded-sm bg-black/85 px-1.5 py-0.5 text-xs font-medium tabular-nums text-white">{time}</span>
        </span>
      </button>
      <div className={cn('min-w-0', featured && 'px-3.5 py-2.5')}>
        {!featured && <p className="text-xs tabular-nums text-fg-muted">#{index + 1}</p>}
        {showVideo ? (
          <Link to={`/videos/${hit.video.id}?t=${hit.start_s}`}
            className={cn('block font-semibold leading-snug hover:underline', featured ? 'text-base' : 'text-sm')}>
            {title}
          </Link>
        ) : (
          <button onClick={() => onPlay(hit)} className="text-sm font-semibold hover:text-accent">{time}</button>
        )}
        {!showVideo && hit.text && <p className="mt-1 line-clamp-2 text-sm text-fg-muted">{hit.text}</p>}
      </div>
    </article>
  )
}
