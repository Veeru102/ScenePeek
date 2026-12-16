import { NavLink, Outlet } from 'react-router-dom'
import { ScanLine } from 'lucide-react'
import { cn } from '@/lib/utils'

const nav = [
  { to: '/', label: 'Library' },
  { to: '/search', label: 'Search' },
  { to: '/system', label: 'System' },
]

export function Layout() {
  return (
    <div className="min-h-full flex flex-col">
      <header className="sticky top-0 z-40 border-b border-border bg-bg-card">
        <div className="mx-auto flex h-14 max-w-7xl items-center justify-between gap-2 px-4 sm:justify-start sm:gap-9 sm:px-6">
          <NavLink to="/" className="flex items-center gap-1.5 text-sm font-semibold tracking-tight sm:gap-2 sm:text-[17px]">
            <span className="grid size-6 place-items-center rounded-md border border-border bg-bg text-fg">
              <ScanLine size={15} />
            </span>
            ScenePeek
          </NavLink>
          <nav aria-label="Main" className="flex h-full items-stretch gap-1 text-[13px] sm:gap-4">
            {nav.map(({ to, label }) => (
              <NavLink
                key={to}
                to={to}
                end={to === '/'}
                className={({ isActive }) =>
                  cn(
                    'flex items-center border-b-2 border-transparent px-1.5 font-medium text-fg-muted hover:text-fg sm:px-2',
                    isActive && 'border-fg font-semibold text-fg',
                  )
                }
              >
                {label}
              </NavLink>
            ))}
          </nav>
        </div>
      </header>
      <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-6 sm:px-6">
        <Outlet />
      </main>
    </div>
  )
}
