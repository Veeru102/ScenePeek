import type { KeyFrame, SearchHit } from '@/api/types'

export function spanFrame(hit: SearchHit, frames?: KeyFrame[], preferredTime = (hit.start_s + hit.end_s) / 2) {
  return frames?.reduce<KeyFrame | undefined>((best, frame) => {
    if (frame.t_s < hit.start_s || frame.t_s >= hit.end_s) return best
    return !best || Math.abs(frame.t_s - preferredTime) < Math.abs(best.t_s - preferredTime) ? frame : best
  }, undefined)
}
