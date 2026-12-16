import { useEffect, useRef, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { AnimatePresence, motion } from 'framer-motion'
import { ChevronDown, SlidersHorizontal, Mic, ScanText, Image, Activity } from 'lucide-react'
import { ApiError } from '@/api/client'
import { useFrames } from '@/api/videos'
import { useSearch } from '@/api/search'
import type { SearchHit, SearchWeights } from '@/api/types'
import { spanFrame } from '@/lib/spanFrame'
import { ResultCard } from '@/components/ResultCard'
import { SearchDiagnostics } from '@/components/SearchDiagnostics'
import { SearchBar } from '@/components/SearchBar'
import { MomentPreview } from '@/components/MomentPreview'
import { type PlayerHandle } from '@/components/VideoPlayer'
import { Badge } from '@/components/ui/badge'
import { cn } from '@/lib/utils'

const EXAMPLES = [
  { icon: Image, label: 'Visual', query: 'three parachutes in the sky' },
  { icon: Mic, label: 'Speech', query: 'organize and measure the best of our energies and skills' },
  { icon: ScanText, label: 'On-screen text', query: 'slide titled B+ Tree Leaf Nodes' },
]

const LANES = ['text', 'lexical', 'visual', 'temporal', 'caption', 'ocr'] as const
const DEFAULT_WEIGHTS = { text: 1, lexical: 0.8, visual: 0.8, temporal: 0, caption: 0, ocr: 0.6 } as const

function readControls(params: URLSearchParams) {
  const weights: SearchWeights = {}
  for (const k of LANES) {
    const v = params.get(`w.${k}`)
    if (v != null && Number.isFinite(Number(v)) && Number(v) >= 0 && Number(v) <= 2) weights[k] = Number(v)
  }
  return {
    weights,
    rerank: params.get('rerank') === '1',
    fusion: (params.get('fusion') === 'rrf' ? 'rrf' : 'weighted') as 'rrf' | 'weighted',
  }
}

export function SearchPage() {
  const [params, setParams] = useSearchParams()
  const [engineering, setEngineering] = useState(false)
  return <SearchView
    key={params.toString()}
    params={params}
    updateParams={setParams}
    engineering={engineering}
    toggleEngineering={() => setEngineering((open) => !open)}
  />
}

function SearchView({ params, updateParams, engineering, toggleEngineering }: {
  params: URLSearchParams
  updateParams: (params: URLSearchParams) => void
  engineering: boolean
  toggleEngineering: () => void
}) {
  const q = params.get('q') ?? ''
  const mode = params.get('mode') === 'transcript' ? 'transcript' : 'multimodal'
  const switchMode = (mode: 'multimodal' | 'transcript') => {
    const next = new URLSearchParams(params)
    if (mode === 'transcript') next.set('mode', mode)
    else next.delete('mode')
    updateParams(next)
  }
  const search = useSearch()
  const initial = readControls(params)
  const [advanced, setAdvanced] = useState(Object.keys(initial.weights).length > 0 || initial.rerank || initial.fusion !== 'weighted')
  const [weights, setWeights] = useState<SearchWeights>(initial.weights)
  const [rerank, setRerank] = useState(initial.rerank)
  const [fusion, setFusion] = useState<'rrf' | 'weighted'>(initial.fusion)
  // undefined previews the first result paused. null explicitly closes it.
  const [playing, setPlaying] = useState<SearchHit | null>()
  const player = useRef<PlayerHandle>(null)
  const preview = useRef<HTMLElement>(null)

  const run = (query: string) => {
    // ranking controls live in the URL so a tuned search is shareable / survives reload
    const next: Record<string, string> = { q: query }
    for (const k of LANES) if (weights[k] != null) next[`w.${k}`] = String(weights[k])
    if (rerank) next.rerank = '1'
    if (fusion !== 'weighted') next.fusion = fusion
    if (mode === 'transcript') next.mode = mode
    const nextParams = new URLSearchParams(next)
    if (nextParams.toString() === params.toString()) {
      setPlaying(undefined)
      search.mutate({ q: query, limit: 20, weights, rerank, fusion, mode, include_visual_trace: true })
    } else {
      updateParams(nextParams)
    }
  }
  const { mutate } = search
  const submitted = useRef(false)
  useEffect(() => {
    // SearchView remounts for each URL. StrictMode replays this effect on mount.
    if (q && !submitted.current) {
      submitted.current = true
      mutate({ q, limit: 20, ...readControls(params), mode, include_visual_trace: true })
    }
  }, [params, q, mutate, mode])
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const t = e.target as HTMLElement | null
      if (e.key === '/' && t?.tagName !== 'INPUT' && t?.tagName !== 'TEXTAREA') {
        e.preventDefault()
        document.querySelector<HTMLInputElement>('input[data-search-input]')?.focus()
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [])

  const res = search.data
  const busy = search.error instanceof ApiError && search.error.status === 503
  const hits = res?.hits ?? []
  const selected = playing === undefined ? hits[0] : playing
  const { data: frames } = useFrames(selected?.video.id)
  const playResult = (hit: SearchHit) => {
    if (selected?.video.id === hit.video.id) player.current?.seek(hit.start_s)
    setPlaying(hit)
    if (!window.matchMedia('(min-width: 1024px)').matches) {
      requestAnimationFrame(() => preview.current?.scrollIntoView({ block: 'start' }))
    }
  }
  const plan = res?.plan as { speech_q?: string; visual_q?: string; ocr_q?: string; cues?: string[]; source?: string } | undefined

  return (
    <div className="space-y-5">
      <div className={cn('mx-auto space-y-4', !q && 'max-w-4xl sm:pt-16')}>
        {!q && (
          <div className="text-center">
            <h1 className="text-3xl sm:text-5xl font-semibold tracking-tight">Find a moment in your videos</h1>
            <p className="mt-2 text-sm text-fg-muted">
              Search what was <span className="text-speech">said</span>, what was <span className="text-visual">shown</span>, and what was{' '}
              <span className="text-ocr">on screen</span> — across your whole library.
            </p>
          </div>
        )}
        <SearchBar initial={q} onSubmit={run} loading={search.isPending} autoFocus={!q} />
        {!q && (
          <section className="pt-5">
            <h2 className="mb-3 text-sm font-semibold">Try a search from the demo library</h2>
            <div className="grid gap-3 sm:grid-cols-3">
              {EXAMPLES.map(({query, label, icon: Icon}) => (
                <button key={query} onClick={() => run(query)} className="flex flex-col items-start gap-3 rounded-xl border border-border bg-bg-card p-5 text-left text-sm hover:border-accent">
                  <span className="flex items-center gap-2 font-semibold text-accent"><Icon size={18} /> {label}</span>
                  <span className="block">{query}</span>
                </button>
              ))}
            </div>
          </section>
        )}
        <div className="flex flex-wrap items-center justify-between gap-2 text-sm text-fg-muted">
          {res && <h1 className="mr-auto text-lg font-semibold text-fg" aria-live="polite">{hits.length} {hits.length === 1 ? 'result' : 'results'}</h1>}
          {q && <div className="inline-flex rounded-lg border border-border bg-bg-card p-1 text-xs" role="group" aria-label="Search mode">
            {(['multimodal', 'transcript'] as const).map(value => (
              <button key={value} type="button" aria-pressed={mode === value} onClick={() => switchMode(value)}
                className={cn('rounded-md px-3 py-1.5 font-medium', mode === value && 'bg-fg text-white')}>
                {value === 'multimodal' ? 'Multimodal' : 'Transcript only'}
              </button>
            ))}
          </div>}
          {engineering && mode === 'multimodal' && <button onClick={() => setAdvanced((a) => !a)} className="inline-flex items-center gap-1 hover:text-fg">
            <SlidersHorizontal size={13} /> Ranking controls <ChevronDown size={13} className={cn('transition-transform', advanced && 'rotate-180')} />
          </button>}
          {res && (
            <button
              onClick={toggleEngineering}
              aria-expanded={engineering}
              className="inline-flex items-center gap-1 rounded-lg border border-border bg-bg-card px-3 py-2 text-accent"
            >
              <Activity size={16} /> Engineering <ChevronDown size={13} className={cn('transition-transform', engineering && 'rotate-180')} />
            </button>
          )}
        </div>
        <AnimatePresence>
          {engineering && advanced && mode === 'multimodal' && (
            <motion.div initial={{ opacity: 0, height: 0 }} animate={{ opacity: 1, height: 'auto' }} exit={{ opacity: 0, height: 0 }} className="overflow-hidden">
              <div className="grid grid-cols-2 gap-4 rounded-xl border border-border bg-bg-card p-4 text-xs sm:grid-cols-4 lg:grid-cols-6">
                {LANES.map((k) => (
                  <label key={k} className="space-y-1">
                    <div className="flex justify-between capitalize text-fg-muted">
                      <span>{k === 'text' ? 'speech' : k === 'ocr' ? 'on-screen' : k === 'temporal' ? 'motion' : k}</span>
                      <span className="font-mono">{(weights[k] ?? DEFAULT_WEIGHTS[k]).toFixed(1)}</span>
                    </div>
                    <input
                      type="range" min={0} max={2} step={0.1}
                      value={weights[k] ?? DEFAULT_WEIGHTS[k]}
                      onChange={(e) => setWeights((w) => ({ ...w, [k]: Number(e.target.value) }))}
                      className="w-full accent-[var(--color-accent)]"
                    />
                  </label>
                ))}
                <label className="flex items-center gap-2"><input type="checkbox" checked={rerank} onChange={(e) => setRerank(e.target.checked)} /> Cross-encoder rerank</label>
                <label className="flex items-center gap-2">
                  Fusion
                  <select value={fusion} onChange={(e) => setFusion(e.target.value as 'rrf' | 'weighted')} className="rounded border border-border bg-bg-elev px-1 py-0.5">
                    <option value="rrf">RRF</option>
                    <option value="weighted">Weighted</option>
                  </select>
                </label>
                <button onClick={() => q && run(q)} className="col-span-2 justify-self-end rounded-md bg-accent px-3 py-1 font-medium text-white sm:col-span-2">
                  Re-run
                </button>
              </div>
            </motion.div>
          )}
        </AnimatePresence>
        {plan && engineering && (
          <div className="flex flex-wrap items-center gap-1.5 text-xs text-fg-muted">
            <span>Query plan:</span>
            {plan.speech_q && <Badge tone="speech">said: {plan.speech_q}</Badge>}
            {plan.visual_q && plan.visual_q !== plan.speech_q && <Badge tone="visual">shown: {plan.visual_q}</Badge>}
            {plan.ocr_q && plan.ocr_q !== plan.speech_q && plan.ocr_q !== plan.visual_q && <Badge tone="ocr">on screen: {plan.ocr_q}</Badge>}
            {plan.cues?.map((c) => <Badge key={c}>{c}</Badge>)}
            {plan.source === 'llm' && <Badge tone="accent">llm</Badge>}
          </div>
        )}
      </div>

      {search.isError && (
        <div role="alert" className="mx-auto max-w-3xl rounded-xl border border-err/40 bg-err/10 p-4 text-sm">
          <div className="font-medium">{busy ? 'Search is busy' : 'Search failed'}</div>
          <div className="mt-1 text-fg-muted">{busy ? 'Wait a second, then try again.' : search.error?.message}</div>
          <button onClick={() => q && run(q)} className="mt-3 rounded-md border border-border px-3 py-1 text-xs hover:border-accent/60">Retry</button>
        </div>
      )}
      {search.isPending && !res && (
        <div className="mx-auto max-w-3xl space-y-3" aria-busy="true" aria-label="Searching">
          {[0, 1, 2].map((i) => (
            <div key={i} className="flex animate-pulse gap-3 rounded-xl border border-border bg-bg-card p-3">
              <div className="aspect-video w-40 rounded-lg bg-bg-elev sm:w-48" />
              <div className="flex-1 space-y-2 py-1">
                <div className="h-3 w-1/3 rounded bg-bg-elev" />
                <div className="h-3 w-full rounded bg-bg-elev" />
                <div className="h-3 w-5/6 rounded bg-bg-elev" />
              </div>
            </div>
          ))}
        </div>
      )}

      {res && (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-[minmax(0,7fr)_minmax(0,3.4fr)]">
          {engineering && <div className="order-first lg:order-none lg:col-span-2"><SearchDiagnostics result={res} /></div>}
          {selected && (
            <aside ref={preview} className="min-w-0 scroll-mt-20 lg:self-start [@media(min-height:940px)]:lg:sticky [@media(min-height:940px)]:lg:top-20">
              <MomentPreview
                key={selected.video.id}
                hit={selected}
                poster={spanFrame(selected, frames, mode === 'transcript' ? selected.start_s : undefined)?.url}
                trace={res.visual_traces?.[selected.video.id]}
                query={q}
                showScores={engineering}
                player={player}
                autoPlay={!!playing}
                onClose={() => setPlaying(null)}
              />
            </aside>
          )}
          <section aria-label="Ranked results" className={cn("min-w-0 space-y-3", !selected && "lg:col-span-2")}>
            {hits.length === 0 && <div className="rounded-xl border border-border py-12 text-center text-sm text-fg-muted">{mode === 'transcript' ? 'No transcript matches. Switch to Multimodal to search frames and on-screen text.' : 'No matches. Try different wording or index more videos.'}</div>}
            {hits.map((h, i) => (
              <div key={`${h.segment_id}:${h.start_s}:${h.end_s}`}>
                {i < 2 && (
                  <h2 className="mb-2 text-sm font-semibold text-fg-muted">
                    {i === 0 ? 'Top result' : `More results (${hits.length - 1})`}
                  </h2>
                )}
                <ResultCard
                  featured={i === 0}
                  thumbnailAt={mode === 'transcript' ? h.start_s : undefined}
                  hit={h}
                  index={i}
                  frames={selected?.video.id === h.video.id ? frames : undefined}
                  active={selected === h}
                  onPlay={playResult}
                />
              </div>
            ))}
          </section>
        </div>
      )}
    </div>
  )
}
