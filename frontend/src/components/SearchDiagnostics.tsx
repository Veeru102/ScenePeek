import { Link } from 'react-router-dom'
import type { SearchResponse } from '@/api/types'

const stages = [
  ['plan', 'Plan'], ['encode', 'Encode'], ['candidates', 'Retrieve candidates'],
  ['fuse', 'Fuse ranks'], ['rerank', 'Rerank'], ['localize', 'Localize'],
] as const

export function SearchDiagnostics({ result }: { result: SearchResponse }) {
  const times = result.timings_ms
  return (
    <details open className="rounded-xl border border-border bg-bg-card px-4 py-3 text-sm">
      <summary className="cursor-pointer font-medium">Retrieval trace</summary>
      <div className="mt-4 grid gap-5 sm:grid-cols-2">
        <div className="space-y-2">
          <h2 className="text-xs font-medium text-fg-muted">Server wall time · {times.total.toFixed(0)} ms</h2>
          {stages.filter(([key]) => times[key] != null).map(([key, label]) => (
            <div key={key} className="grid grid-cols-[8rem_1fr_4rem] items-center gap-2 text-xs">
              <span>{label}</span>
              <div className="h-1.5 overflow-hidden rounded-full bg-bg-elev">
                <div className="h-full bg-accent" style={{ width: `${Math.min(100, 100 * times[key] / Math.max(1, times.total))}%` }} />
              </div>
              <span className="text-right font-mono">{times[key].toFixed(1)} ms</span>
            </div>
          ))}
          {times.encode_queue != null && <p className="text-xs text-fg-muted">
            Encode includes {times.encode_queue.toFixed(1)} ms waiting and {times.encode_compute?.toFixed(1)} ms computing.
          </p>}
        </div>
        <div className="space-y-2 text-xs">
          <h2 className="font-medium text-fg-muted">{result.total_candidates} fused candidates</h2>
          {Object.entries(result.lane_sizes ?? {}).map(([lane, count]) => (
            <div key={lane} className="flex justify-between border-b border-border pb-1">
              <span>{lane}</span><span className="font-mono">{count}</span>
            </div>
          ))}
          <Link to="/system" className="inline-block text-accent hover:underline">Open system metrics</Link>
        </div>
      </div>
    </details>
  )
}
