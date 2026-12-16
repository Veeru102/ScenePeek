import { useState, type RefObject } from 'react'
import { Link } from 'react-router-dom'
import { Link2, RotateCcw, ArrowUpRight, Mic, ScanText, X } from 'lucide-react'
import type { SearchHit } from '@/api/types'
import { VideoPlayer, type PlayerHandle } from '@/components/VideoPlayer'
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

export function MomentPreview({ hit, player, autoPlay, query, onClose }: {
  onClose: () => void
  query: string
  hit: SearchHit
  player: RefObject<PlayerHandle | null>
  autoPlay: boolean
}) {
  const { start_s: start, end_s: end, video } = hit
  const href = `/videos/${video.id}?t=${start}`
  const duration = video.duration_s
  return (
    <div className="overflow-hidden rounded-2xl border border-border bg-bg-card shadow-sm">
      <VideoPlayer ref={player} src={video.playback_url} startAt={start} autoPlay={autoPlay} className="aspect-video w-full bg-black" />
      <div className="space-y-3 p-4">
        <div className="flex items-start justify-between gap-2">
          <h2 className="text-base font-semibold tracking-tight">{video.title}</h2>
          <button className="p-1 text-fg-muted" aria-label="Close player" onClick={onClose}><X size={16} /></button>
        </div>
        <div className="space-y-2">
          <div className="flex justify-between text-xs text-fg-muted">
            <span>Estimated span <strong className="ml-1 font-mono text-sm text-accent">{fmtTime(start)} – {fmtTime(end)}</strong></span>
            <span>{fmtTime(duration)} total</span>
          </div>
          {duration != null && duration > 0 && (
            <div className="relative h-2 overflow-hidden rounded-full bg-bg-elev">
              <div className="absolute inset-y-0 min-w-1 rounded-full bg-accent" style={{ left: start / duration * 100 + '%', width: (end - start) / duration * 100 + '%' }} />
            </div>
          )}
        </div>
        <div className="flex flex-wrap items-center gap-2 sm:gap-4 text-xs sm:text-sm font-medium text-accent">
          <button className="inline-flex items-center gap-2 rounded-lg bg-accent px-2 sm:px-3 py-2 text-white" onClick={() => player.current?.seek(start)}>
            <RotateCcw size={14} /> Play from {fmtTime(start)}
          </button>
          <CopyLink key={href} href={href} />
          <Link className="inline-flex items-center gap-1 hover:underline" to={href}>Open video <ArrowUpRight size={16} /></Link>
        </div>
        <section className="space-y-2 border-t border-border pt-4 text-sm leading-relaxed">
          {hit.text && <><h3 className="flex items-center gap-2 font-semibold text-speech"><Mic size={15} /> Nearby transcript</h3><p><Evidence text={hit.text} query={query} /></p></>}
          {hit.ocr_text && <><h3 className="flex items-center gap-2 font-semibold text-ocr"><ScanText size={15} /> Nearby on-screen text</h3><p className="max-h-32 overflow-auto whitespace-pre-line"><Evidence text={hit.ocr_text} query={query} /></p></>}
          <p className="text-xs text-fg-muted">{hit.text || hit.ocr_text
            ? 'Nearby text can extend beyond the estimated span.'
            : 'No nearby speech or on-screen text. Play the video to inspect the visual match.'}</p>
        </section>
      </div>
    </div>
  )
}
