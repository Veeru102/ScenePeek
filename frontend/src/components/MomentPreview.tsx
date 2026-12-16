import { useState, type RefObject } from 'react'
import { Link } from 'react-router-dom'
import { Link2, Play, ArrowUpRight, X } from 'lucide-react'
import type { SearchHit } from '@/api/types'
import { VideoPlayer, type PlayerHandle } from '@/components/VideoPlayer'
import { RelevanceTimeline } from '@/components/RelevanceTimeline'
import { mediaTitle } from '@/lib/mediaTitle'
import { WhyPanel } from '@/components/WhyPanel'
import { fmtTime } from '@/lib/utils'

function CopyLink({ href }: { href: string }) {
  const [status, setStatus] = useState('Copy timestamp')
  async function copy() {
    try {
      await navigator.clipboard.writeText(new URL(href, window.location.href).href)
      setStatus('Link copied')
    } catch {
      setStatus('Copy the Open video link instead')
    }
  }
  return <button onClick={copy} className="inline-flex items-center gap-1 hover:underline" aria-live="polite">
    <Link2 size={15} /> {status}
  </button>
}

function Evidence({ text, query }: { text: string; query: string }) {
  const phrase = query.trim()
  const i = text.toLowerCase().indexOf(phrase.toLowerCase())
  if (!phrase || i < 0) return text
  return <>{text.slice(0, i)}<mark>{text.slice(i, i + phrase.length)}</mark>{text.slice(i + phrase.length)}</>
}

export function MomentPreview({ hit, player, autoPlay, query, onClose, trace, poster, showScores }: {
  onClose: () => void
  poster?: string
  trace?: [number, number][]
  showScores?: boolean
  query: string
  hit: SearchHit
  player: RefObject<PlayerHandle | null>
  autoPlay: boolean
}) {
  const [playhead, setPlayhead] = useState<number | null>(null)
  const { start_s: start, end_s: end, video } = hit
  const href = `/videos/${video.id}?t=${start}`
  const duration = video.duration_s
  const hasTrace = !!trace?.length && !!duration
  const exactSpeech = !!query.trim() && hit.text.toLowerCase().includes(query.trim().toLowerCase())
  const transcript = hit.text.trim()
  const onScreen = hit.ocr_text.trim()
  const span = `${fmtTime(start)}–${fmtTime(end)}`

  return (
    <div>
      <div className="mb-3 flex items-start justify-between gap-3">
        <div>
          <h2 className="text-2xl font-bold leading-tight tracking-tight sm:text-[29px]">{mediaTitle(video.title)}</h2>
          <p className="mt-1 flex flex-wrap items-center gap-2 text-sm text-fg-muted">
            <strong className="tabular-nums text-accent">{span}</strong>
            <span aria-hidden="true">·</span> {hasTrace ? 'Estimated moment' : 'Indexed segment'}
          </p>
        </div>
        <button className="rounded-md p-2 text-fg-muted hover:bg-bg-elev" aria-label="Close player" onClick={onClose}><X size={17} /></button>
      </div>

      <div className="overflow-hidden rounded-lg bg-black">
        <VideoPlayer ref={player} src={video.playback_url} poster={poster} preload="auto" startAt={start}
          autoPlay={autoPlay} onTime={setPlayhead} className="block aspect-video w-full" />
        {hasTrace && <RelevanceTimeline points={trace} start={start} end={end} duration={duration}
          playhead={playhead ?? start} onSeek={time => player.current?.seek(time, false)} showScores={showScores} />}
      </div>

      <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-2 text-sm font-medium text-fg">
        <button className="inline-flex items-center gap-2 rounded-lg bg-fg px-3 py-2 text-white hover:bg-accent"
          onClick={() => player.current?.seek(start)}>
          <Play size={14} fill="currentColor" /> Play from {fmtTime(start)}
        </button>
        <CopyLink key={href} href={href} />
        <Link className="inline-flex items-center gap-1 hover:underline" to={href}>Open video <ArrowUpRight size={16} /></Link>
      </div>

      {(transcript || onScreen || showScores) && (
        <section aria-label="Nearby evidence" className="mt-4 space-y-2 border-t border-border pt-3 text-sm">
          {transcript && (exactSpeech || !hasTrace ? (
            <div className="space-y-1">
              <h3 className="text-xs font-semibold text-fg-muted">Nearby transcript</h3>
              <p className="leading-relaxed"><Evidence text={transcript} query={query} /></p>
            </div>
          ) : (
            <details>
              <summary className="font-medium text-fg-muted">Nearby transcript</summary>
              <p className="pt-2 leading-relaxed"><Evidence text={transcript} query={query} /></p>
            </details>
          ))}
          {onScreen && <details>
            <summary className="font-medium text-fg-muted">Nearby on-screen text</summary>
            <p className="max-h-40 overflow-auto whitespace-pre-line pt-2 leading-relaxed">
              <Evidence text={onScreen} query={query} />
            </p>
          </details>}
          {showScores && <WhyPanel hit={hit} showEvidence={false} />}
        </section>
      )}
    </div>
  )
}
