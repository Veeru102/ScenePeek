import { useEffect, useRef, useState } from 'react'
import { Loader2, Search } from 'lucide-react'
import { cn } from '@/lib/utils'

export function SearchBar({
  initial = '',
  placeholder = 'Describe a scene, quote a speaker or enter text from a frame',
  loading,
  onSubmit,
  autoFocus,
  size = 'lg',
}: {
  initial?: string
  placeholder?: string
  loading?: boolean
  onSubmit: (q: string) => void
  autoFocus?: boolean
  size?: 'lg' | 'md'
}) {
  const [q, setQ] = useState(initial)
  const ref = useRef<HTMLInputElement>(null)
  useEffect(() => {
    if (autoFocus) ref.current?.focus()
  }, [autoFocus])
  return (
    <form
      onSubmit={(e) => {
        e.preventDefault()
        if (q.trim()) onSubmit(q.trim())
      }}
      className={cn(
        'flex items-center gap-2.5 rounded-[7px] border border-border bg-bg-card pr-1.5 shadow-[0_1px_2px_#1f253009] focus-within:border-accent focus-within:outline focus-within:outline-1 focus-within:outline-accent',
        size === 'lg' ? 'pl-4' : 'pl-3',
      )}
    >
      {loading ? <Loader2 size={17} className="animate-spin text-accent" /> : <Search size={17} className="text-fg-dim" />}
      <input
        ref={ref}
        value={q}
        onChange={(e) => setQ(e.target.value)}
        placeholder={placeholder}
        aria-label="Search query"
        maxLength={500}
        data-search-input=""
        className={cn('min-w-0 w-full bg-transparent outline-none placeholder:text-fg-dim', size === 'lg' ? 'h-12 text-[15px]' : 'h-9 text-sm')}
      />
      <button
        type="submit"
        className={cn(
          'rounded-[5px] bg-fg px-3 font-semibold text-white transition-colors hover:bg-fg-muted disabled:opacity-45',
          size === 'lg' ? 'h-8 px-4 text-sm' : 'h-7 text-xs',
        )}
        disabled={!q.trim() || loading}
      >
        Search
      </button>
    </form>
  )
}
