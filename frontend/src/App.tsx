import { MotionConfig } from 'framer-motion'
import { lazy, Suspense } from 'react'
import { BrowserRouter, Route, Routes } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { Layout } from '@/components/Layout'
import { LibraryPage } from '@/pages/Library'
import { SearchPage } from '@/pages/Search'

const VideoDetailPage = lazy(() => import('@/pages/VideoDetail').then(({ VideoDetailPage }) => ({ default: VideoDetailPage })))
const SystemPage = lazy(() => import('@/pages/System').then(({ SystemPage }) => ({ default: SystemPage })))

const queryClient = new QueryClient({
  defaultOptions: { queries: { staleTime: 2000, retry: 1 } },
})

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <MotionConfig reducedMotion="user">
          <Routes>
            <Route element={<Layout />}>
              <Route path="/" element={<LibraryPage />} />
              <Route path="/search" element={<SearchPage />} />
              <Route path="/videos/:id" element={<Suspense fallback={<p role="status">Loading video…</p>}><VideoDetailPage /></Suspense>} />
              <Route path="/system" element={<Suspense fallback={<p role="status">Loading system metrics…</p>}><SystemPage /></Suspense>} />
            </Route>
          </Routes>
        </MotionConfig>
      </BrowserRouter>
    </QueryClientProvider>
  )
}
