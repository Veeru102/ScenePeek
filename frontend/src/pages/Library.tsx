import { useNavigate } from 'react-router-dom'
import { SearchBar } from '@/components/SearchBar'
import { Film } from 'lucide-react'
import { useVideos } from '@/api/videos'
import { UploadDropzone } from '@/components/UploadDropzone'
import { VideoCard } from '@/components/VideoCard'

export function LibraryPage() {
  const navigate = useNavigate()
  const { data: videos, isLoading, error } = useVideos()
  const ready = videos?.filter((v) => v.status === 'ready').length ?? 0
  const processing = videos?.filter((v) => v.status === 'processing' || v.status === 'uploaded').length ?? 0

  return (
    <div className="space-y-6">
      <section className="space-y-5 py-5 sm:py-10">
        <h1 className="text-3xl font-semibold tracking-tight sm:text-5xl">Find a moment in your library</h1>
        <SearchBar onSubmit={q => navigate('/search?q=' + encodeURIComponent(q))} />
      </section>
      <UploadDropzone />
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h2 className="text-xl font-semibold tracking-tight">Videos</h2>
          <p className="mt-1 text-sm text-fg-muted">
            {videos?.length ?? 0} videos · {ready} indexed{processing > 0 && ` · ${processing} processing`}
          </p>
        </div>
      </div>

      {error ? <div role="alert">Couldn’t load the library. {error.message}</div> : isLoading ? (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {Array.from({ length: 4 }).map((_, i) => (
            <div key={i} className="aspect-[4/3] rounded-xl skeleton" />
          ))}
        </div>
      ) : videos && videos.length > 0 ? (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {videos.map((v, i) => (
            <VideoCard key={v.id} video={v} index={i} />
          ))}
        </div>
      ) : (
        <div className="flex flex-col items-center gap-2 rounded-xl border border-border py-16 text-center text-fg-muted">
          <Film size={28} className="text-fg-dim" />
          <div className="text-sm">Upload a video above or run make seed-demo to try the sample library.</div>
        </div>
      )}
    </div>
  )
}
