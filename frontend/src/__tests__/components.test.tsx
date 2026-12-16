import { MomentPreview } from '@/components/MomentPreview'
import { fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { ResultCard } from '@/components/ResultCard'
import { SearchDiagnostics } from '@/components/SearchDiagnostics'
import { describe, expect, it, vi } from 'vitest'
import { SignalChips } from '@/components/SignalChips'
import { WhyPanel } from '@/components/WhyPanel'
import type { SearchHit } from '@/api/types'

const hit: SearchHit = {
  segment_id: 's1',
  video: { id: 'v1', title: 'Lecture', duration_s: 100, poster_url: null, playback_url: null },
  start_s: 12,
  end_s: 22,
  score: 0.71,
  signals: { text: 0.8, caption: 0.64, ocr: 0.33, rerank: 0.9, fused: 0.04 },
  text: 'hello',
  snippet_html: 'hello',
  ocr_text: 'SLIDE TITLE',
  caption_text: 'a robot standing in a room',
  keyframe_url: null,
}

describe('SignalChips', () => {
  it('renders one chip per lane present, including captions, and skips missing lanes', () => {
    render(<SignalChips signals={hit.signals} />)
    expect(screen.getByText('Speech')).toBeInTheDocument()
    expect(screen.getByText('Caption')).toBeInTheDocument()
    expect(screen.getByText('On-screen')).toBeInTheDocument()
    expect(screen.queryByText('Visual')).not.toBeInTheDocument()
  })
})

describe('WhyPanel', () => {
  it('explains the ranking with per-lane scores, fusion, rerank, caption and OCR text', () => {
    render(<WhyPanel hit={hit} />)
    expect(screen.getByRole('region', { name: /why this result/i })).toBeInTheDocument()
    expect(screen.getByText('Caption')).toBeInTheDocument()
    expect(screen.getByText('0.64')).toBeInTheDocument()
    expect(screen.getByText(/cross-encoder 0.900/)).toBeInTheDocument()
    expect(screen.getByText(/final 0.710/)).toBeInTheDocument()
    expect(screen.getByText('a robot standing in a room')).toBeInTheDocument()
    expect(screen.getByText('SLIDE TITLE')).toBeInTheDocument()
  })
})

it('keeps fractional timestamp links and leaves evidence to the preview', () => {
  const text = '<img src=x onerror=alert(1)>'
  render(<MemoryRouter><ResultCard
    hit={{ ...hit, start_s: 12.34, text, snippet_html: text }}
    index={0}
    onPlay={() => undefined}
  /></MemoryRouter>)
  expect(screen.getByRole('link', { name: 'Lecture' })).toHaveAttribute('href', '/videos/v1?t=12.34')
  expect(screen.queryByText(text)).not.toBeInTheDocument()
  expect(screen.queryByRole('img')).not.toBeInTheDocument()
})

it('distinguishes encoder queue time from stage wall time', () => {
  render(<MemoryRouter><SearchDiagnostics result={{
    query: 'lecture', plan: {}, hits: [], total_candidates: 38,
    lane_sizes: { dense: 21 }, timings_ms: { total: 185, encode: 40, encode_queue: 15, encode_compute: 25 },
  }} /></MemoryRouter>)
  expect(screen.getByText('38 fused candidates')).toBeInTheDocument()
  expect(screen.getByText('21')).toBeInTheDocument()
  expect(screen.getByText(/15.0 ms waiting and 25.0 ms computing/)).toBeInTheDocument()
})

it('prefers a frame inside a localized span over a nearby segment thumbnail', () => {
  const { container } = render(<MemoryRouter><ResultCard
    hit={{ ...hit, keyframe_url: '/previous.jpg' }}
    frames={[{ t_s: 11, url: '/before.jpg', caption: '' }, { t_s: 12, url: '/inside.jpg', caption: '' }]}
    index={0}
    onPlay={() => undefined}
  /></MemoryRouter>)
  expect(container.querySelector('img')).toHaveAttribute('src', '/inside.jpg')
})

it('highlights plain text and copies the precise application link without signing parameters', async () => {
  const writeText = vi.fn().mockResolvedValue(undefined)
  const original = Object.getOwnPropertyDescriptor(navigator, 'clipboard')
  Object.defineProperty(navigator, 'clipboard', { configurable: true, value: { writeText } })
  try {
    const { container } = render(<MemoryRouter><MomentPreview
      hit={{ ...hit, start_s: 12.34, text: 'Hello <img src=x>', snippet_html: '<img src=x>' }}
      player={{ current: null }} query="hello" autoPlay={false} onClose={() => undefined}
    /></MemoryRouter>)
    expect(container.querySelector('mark')).toHaveTextContent('Hello')
    expect(container.querySelector('img')).toBeNull()
    fireEvent.click(screen.getByText('Copy timestamp'))
    expect(await screen.findByText('Link copied')).toBeInTheDocument()
    expect(writeText).toHaveBeenCalledWith(new URL('/videos/v1?t=12.34', location.href).href)
  } finally {
    if (original) Object.defineProperty(navigator, 'clipboard', original)
    else Reflect.deleteProperty(navigator, 'clipboard')
  }
})

it('keeps noisy OCR inspectable without expanding it in the visual preview', () => {
  const { container } = render(<MemoryRouter><MomentPreview
    hit={{ ...hit, text: '', ocr_text: '<img src=x> 00L0' }}
    player={{ current: null }} query="crater" autoPlay={false} onClose={() => undefined}
    trace={[[12, 0.1], [13, 0.2]]}
  /></MemoryRouter>)
  const disclosure = screen.getByText('Nearby on-screen text').closest('details')
  expect(disclosure).not.toHaveAttribute('open')
  expect(disclosure).toHaveTextContent('<img src=x> 00L0')
  expect(container.querySelector('img')).toBeNull()
  expect(screen.getByRole('link', { name: 'Open video' })).toHaveAttribute('href', '/videos/v1?t=12')
})

it('shows friendly demo labels without changing the video timestamp URL', () => {
  render(<MemoryRouter><ResultCard
    hit={{ ...hit, video: { ...hit.video, title: 'Field Notes 01' } }}
    index={0} onPlay={() => undefined}
  /></MemoryRouter>)
  expect(screen.getByRole('link', { name: 'Steam at Vatican Station' }))
    .toHaveAttribute('href', '/videos/v1?t=12')
})
