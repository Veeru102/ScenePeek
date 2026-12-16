import { Image, ScanText } from 'lucide-react'
import type { SearchHit } from '@/api/types'

const LANES: { key: string; label: string; hint: string }[] = [
  { key: 'text', label: 'Speech (dense)', hint: 'cosine similarity of the transcript embedding' },
  { key: 'lexical', label: 'Keyword (FTS)', hint: 'Postgres full-text rank on the transcript' },
  { key: 'visual', label: 'Visual (SigLIP)', hint: 'image–text similarity of the best keyframe' },
  { key: 'temporal', label: 'Motion (X-CLIP)', hint: 'text–video similarity of the best 8-second window' },
  { key: 'caption', label: 'Caption', hint: 'similarity to the keyframe caption' },
  { key: 'ocr', label: 'On-screen text', hint: 'full-text / trigram match on OCR text' },
]

/** How a hit earned its rank: the per-lane candidate scores, the fused score, and the reranker's say. */
export function WhyPanel({ hit, showEvidence = true }: { hit: SearchHit; showEvidence?: boolean }) {
  const s = hit.signals
  const present = LANES.filter((l) => s[l.key] != null)

  return (
    <div className="mt-2 space-y-2 rounded-lg border border-border bg-bg-elev/60 p-3 text-xs" role="region" aria-label="Why this result">
      <p>Raw ranking signals use different scales. They are not probabilities.</p>
      {s.span != null && <p>Span contrast compares mean frame similarity inside and outside this interval.</p>}
      <div className="space-y-1.5">
        {present.map((l) => (
          <div key={l.key} className="grid grid-cols-[1fr_auto] items-center gap-2" title={l.hint}>
            <span className="truncate text-fg-muted">{l.label}</span>
            <span className="text-right font-mono text-fg-muted">{s[l.key].toFixed(2)}</span>
          </div>
        ))}
        {present.length === 0 && s.span == null && s.video == null && <div className="text-fg-dim">No per-lane scores recorded</div>}
      </div>
      <div className="flex flex-wrap gap-x-4 gap-y-1 border-t border-border pt-2 font-mono text-fg-muted">
        {s.span != null && <span>span contrast {s.span.toFixed(3)}</span>}
        {s.video != null && <span>video rank signal {s.video.toFixed(3)}</span>}
        {s.fused != null && <span>fused {s.fused.toFixed(4)}</span>}
        {s.rerank != null && <span>cross-encoder {s.rerank.toFixed(3)}</span>}
        <span>final {hit.score.toFixed(3)}</span>
      </div>
      {showEvidence && hit.caption_text && (
        <p className="flex items-start gap-1 text-visual/90">
          <Image size={12} className="mt-0.5 shrink-0" />
          <span>{hit.caption_text}</span>
        </p>
      )}
      {showEvidence && hit.ocr_text && (
        <p className="flex items-start gap-1 text-ocr/90">
          <ScanText size={12} className="mt-0.5 shrink-0" />
          <span className="line-clamp-3">{hit.ocr_text.replace(/\n/g, ' · ')}</span>
        </p>
      )}
    </div>
  )
}
