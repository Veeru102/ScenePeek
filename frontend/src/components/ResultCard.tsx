import { useState } from 'react'
import { Link } from 'react-router-dom'
import { motion } from 'framer-motion'
import { ChevronDown, Play } from 'lucide-react'
import type { KeyFrame, SearchHit } from '@/api/types'
import { WhyPanel } from '@/components/WhyPanel'
import { cn, fmtTime } from '@/lib/utils'

export function ResultCard({
  hit,
  index,
  active,
  onPlay,
  showVideo = true,
  frames,
}: {
  hit: SearchHit
  index: number
  active?: boolean
  onPlay: (hit: SearchHit) => void
  showVideo?: boolean
  frames?: KeyFrame[]
}) {
  // A segment can overlap multiple hits. Prefer a filmstrip frame in this hit.
  const frame = frames?.find(f => f.t_s >= hit.start_s && f.t_s < hit.end_s)
  const thumbnail = frame?.url || hit.keyframe_url || hit.video.poster_url
  const [why, setWhy] = useState(false)
  return (
    <motion.article
      initial={{ opacity: 0, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ delay: Math.min(index * 0.03, 0.3) }}
      className={cn(
        'group rounded-xl border border-border bg-bg-card p-3 transition-colors hover:border-border-strong',
        active && 'border-accent bg-accent/5 ring-1 ring-accent',
      )}
    >
      <div className="flex items-start gap-3">
        <button
          onClick={() => onPlay(hit)}
          className="relative w-[35%] max-w-44 shrink-0 overflow-hidden rounded-lg bg-black"
          aria-label={`Play ${hit.video.title} from ${fmtTime(hit.start_s)}`}
          aria-pressed={active}
        >
          <span className="block aspect-video">
            {thumbnail && (
              <img src={thumbnail} alt="" className="h-full w-full object-cover" loading="lazy" />
            )}
          </span>
          <span className="absolute bottom-1.5 left-1.5 rounded-full bg-black/70 p-1.5 text-white group-hover:bg-accent">
            <Play size={12} fill="currentColor" />
          </span>
        </button>
        <div className="min-w-0 flex-1 space-y-1">
          <button className="block font-mono text-sm font-bold text-accent hover:underline" onClick={() => onPlay(hit)}>
            {fmtTime(hit.start_s)} – {fmtTime(hit.end_s)}
          </button>
          {showVideo && <Link to={`/videos/${hit.video.id}?t=${hit.start_s}`} className="line-clamp-2 text-sm font-semibold hover:text-accent">
            {hit.video.title}
          </Link>}
          <p className="line-clamp-2 text-xs leading-5 text-fg-muted">
            {hit.text || hit.ocr_text.split('\n').filter(Boolean).slice(0, 4).join(' · ') || hit.caption_text || (frame ? 'Video frame' : 'Nearby frame')}
          </p>
          <button onClick={() => setWhy(!why)} className="inline-flex items-center gap-1 py-1 text-xs font-medium text-fg-muted hover:text-accent"
            aria-expanded={why} aria-label="Explain why this result ranked here">
            Why this match <ChevronDown size={13} className={why ? 'rotate-180' : ''} />
          </button>
        </div>
      </div>
      {why && <WhyPanel hit={hit} />}
    </motion.article>
  )
}
