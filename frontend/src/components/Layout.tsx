import { NavLink, Outlet } from 'react-router-dom'
import { Activity, Film, Search, ScanLine } from 'lucide-react'
import { cn } from '@/lib/utils'

const nav = [
  { to: '/', label: 'Library', icon: Film },
  { to: '/search', label: 'Search', icon: Search },
  { to: '/system', label: 'System', icon: Activity },
]

export function Layout() {
  return (
    <div className="min-h-full flex flex-col">
      <header className="sticky top-0 z-40 border-b border-border bg-bg-card/95 backdrop-blur">
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between gap-2 px-4 sm:justify-start sm:gap-10 sm:px-6">
          <NavLink to="/" className="flex items-center gap-1 text-sm sm:gap-2 sm:text-lg font-bold tracking-tight">
            <span className="grid h-7 w-7 place-items-center rounded-lg bg-accent text-white">
              <ScanLine size={20} />
            </span>
            ScenePeek
          </NavLink>
          <nav className="flex items-center gap-1 text-xs sm:text-sm">
            {nav.map(({ to, label, icon: Icon }) => (
              <NavLink
                key={to}
                to={to}
                end={to === '/'}
                className={({ isActive }) =>
                  cn(
                    'flex items-center gap-1 rounded-md px-1 py-1.5 sm:gap-1.5 sm:px-3 text-fg-muted transition-colors hover:text-fg',
                    isActive && 'bg-accent/10 font-semibold text-accent',
                  )
                }
              >
                <Icon size={15} className="hidden sm:block" />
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
