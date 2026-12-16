import { fmtTime } from '@/lib/utils'

export function RelevanceTimeline({ points, start, end, duration, playhead, onSeek, showScores }: {
  points: [number, number][]
  start: number
  end: number
  duration: number
  playhead: number
  onSeek: (time: number) => void
  showScores?: boolean
}) {
  const scores = points.map(([, score]) => score)
  const min = Math.min(...scores)
  const range = Math.max(Math.max(...scores) - min, 1e-6)
  const width = 720
  const height = 80
  const x = (time: number) => width * Math.min(1, Math.max(0, time / duration))
  const y = (score: number) => 68 - 57 * (score - min) / range
  const path = points.map(([time, score], i) => {
    const gap = i > 0 && time - points[i - 1][0] > Math.max(3, duration / 250)
    return `${i === 0 || gap ? 'M' : 'L'} ${x(time)} ${y(score)}`
  }).join(' ')
  const nearest = points.reduce((best, point) =>
    Math.abs(point[0] - playhead) < Math.abs(best[0] - playhead) ? point : best)

  return (
    <section aria-label="Visual relevance" className="border-t border-border bg-bg-card px-4 py-3.5 sm:px-5">
      <header className="mb-2.5 flex flex-wrap items-center justify-between gap-x-3 gap-y-1">
        <h3 className="text-[13px] font-semibold">Visual relevance</h3>
        <span className="text-xs tabular-nums text-fg-muted">{fmtTime(playhead)} / {fmtTime(duration)}</span>
      </header>
      <div className="relative rounded-sm focus-within:outline-2 focus-within:outline-offset-2 focus-within:outline-accent">
        <svg aria-hidden="true" viewBox={`0 0 ${width} ${height}`} preserveAspectRatio="none" className="block h-[76px] w-full">
          <rect x={x(start)} y={0} width={Math.max(0, x(end) - x(start))} height={height} className="fill-accent/12" />
          {[0, 40, 80].map(row => <line key={row} x1={0} x2={width} y1={row} y2={row} className="stroke-border" />)}
          {[start, end].map(time => <line key={time} x1={x(time)} x2={x(time)} y1={0} y2={height} className="stroke-accent/35" />)}
          <path d={path} fill="none" className="stroke-accent" strokeWidth={1.6} vectorEffect="non-scaling-stroke" />
          <line x1={x(playhead)} x2={x(playhead)} y1={0} y2={height} className="stroke-fg" strokeWidth={1.5} vectorEffect="non-scaling-stroke" />
        </svg>
        <input type="range" aria-label="Seek on the relevance timeline" aria-valuetext={fmtTime(playhead)}
          min={0} max={duration} step={0.1} value={Math.min(playhead, duration)}
          onChange={event => onSeek(event.target.valueAsNumber)}
          className="absolute inset-0 m-0 h-full w-full cursor-ew-resize opacity-0" />
      </div>
      <div className="mt-1 flex justify-between text-[11px] tabular-nums text-fg-muted" aria-hidden="true">
        {[0, 0.25, 0.5, 0.75, 1].map(fraction => <span key={fraction}>{fmtTime(duration * fraction)}</span>)}
      </div>
      {showScores && <p className="mt-2 text-xs tabular-nums text-fg-muted">
        SigLIP cosine {nearest[1].toFixed(3)} at {fmtTime(nearest[0])}. The score scale is relative to this video.
      </p>}
    </section>
  )
}
