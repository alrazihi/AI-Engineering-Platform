import { useEffect, useState } from 'react'
import { NavLink, useLocation } from 'react-router-dom'
import { LayoutDashboard, FolderGit2, Terminal, Bot, GitBranch, BookOpen, Settings, ChevronLeft, ChevronRight, ShieldAlert } from 'lucide-react'
import { cn } from '../utils/cn'
import { useAuthStore } from '../store/authStore'

const navigation = [
  { name: 'Dashboard', href: '/dashboard', icon: LayoutDashboard },
  { name: 'Projects', href: '/projects', icon: FolderGit2 },
  { name: 'Terminal', href: '/terminal', icon: Terminal },
  { name: 'AI Assistant', href: '/assistant', icon: Bot },
  { name: 'Git', href: '/git', icon: GitBranch },
  { name: 'Memory', href: '/memory', icon: BookOpen },
  { name: 'Settings', href: '/settings', icon: Settings },
]

export function Sidebar({ open, setOpen }: { open: boolean; setOpen: (open: boolean) => void }) {
  const [collapsed, setCollapsed] = useState(false)
  const location = useLocation()
  const { user } = useAuthStore()
  const isAdmin = user?.role === 'admin' || user?.role === 'super_admin'

  // Close the mobile drawer when the route changes
  useEffect(() => {
    setOpen(false)
  }, [location.pathname, setOpen])

  return (
    <>
      {open && (
        <div
          className="fixed inset-0 z-30 bg-black/50 lg:hidden"
          onClick={() => setOpen(false)}
          aria-hidden="true"
        />
      )}
      <aside
        className={cn(
          'sidebar fixed inset-y-0 left-0 z-40 flex flex-col bg-dark-bgSecondary border-r border-dark-border transition-all duration-200 lg:static lg:translate-x-0',
          open ? 'translate-x-0' : '-translate-x-full lg:translate-x-0',
          collapsed ? 'sidebar-collapsed' : 'w-64'
        )}
      >
        <div className="flex h-16 items-center justify-between px-4 border-b border-dark-border">
          {!collapsed && (
            <h1 className="text-lg font-semibold text-dark-text truncate">
              AI Platform
            </h1>
          )}
          <button
            onClick={() => setCollapsed(!collapsed)}
            className="btn-ghost p-1.5 rounded-lg"
            aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
          >
            {collapsed ? <ChevronRight className="h-5 w-5" /> : <ChevronLeft className="h-5 w-5" />}
          </button>
        </div>

        <nav className="flex-1 overflow-y-auto p-3 space-y-1 panel-overflow" aria-label="Main navigation">
          {navigation.map((item) => {
            const isActive = location.pathname === item.href || location.pathname.startsWith(item.href + '/')
            return (
              <NavLink
                key={item.name}
                to={item.href}
                className={({ isActive: active }) => cn(
                  'flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-colors duration-150',
                  'hover:bg-dark-bgTertiary hover:text-dark-text',
                  active
                    ? 'bg-dark-bg text-dark-text shadow-sm'
                    : 'text-dark-textSecondary',
                  collapsed && 'justify-center px-2'
                )}
                aria-current={isActive ? 'page' : undefined}
                title={collapsed ? item.name : undefined}
              >
                <item.icon className="h-5 w-5 flex-shrink-0" aria-hidden="true" />
                {!collapsed && <span>{item.name}</span>}
              </NavLink>
            )
          })}
          {isAdmin && (
            <NavLink
              to="/admin"
              className={({ isActive: active }) => cn(
                'flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-colors duration-150',
                'hover:bg-dark-bgTertiary hover:text-dark-text',
                active
                  ? 'bg-dark-bg text-dark-text shadow-sm'
                  : 'text-dark-textSecondary',
                collapsed && 'justify-center px-2'
              )}
              aria-current={location.pathname === '/admin' ? 'page' : undefined}
              title={collapsed ? 'Admin' : undefined}
            >
              <ShieldAlert className="h-5 w-5 flex-shrink-0" aria-hidden="true" />
              {!collapsed && <span>Admin</span>}
            </NavLink>
          )}
        </nav>

        <div className="p-3 border-t border-dark-border">
          <div className="flex items-center gap-3 px-3 py-2">
            <div className="avatar avatar-sm">AI</div>
            {!collapsed && (
              <div className="flex-1 min-w-0">
                <p className="text-sm font-medium text-dark-text truncate">AI Assistant</p>
                <p className="text-xs text-dark-textMuted truncate">Ready to help</p>
              </div>
            )}
          </div>
        </div>
      </aside>
    </>
  )
}
