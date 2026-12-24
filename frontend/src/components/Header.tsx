import { Menu, Bell, Search, User, LogOut, ChevronDown } from 'lucide-react'
import { useState, useRef, useEffect } from 'react'
import { useAuthStore } from '../store/authStore'

export function Header({ onLogout, setSidebarOpen }: { onLogout: () => void; setSidebarOpen: (open: boolean) => void }) {
  const [showProfileMenu, setShowProfileMenu] = useState(false)
  const [showNotifications, setShowNotifications] = useState(false)
  const [searchQuery, setSearchQuery] = useState('')
  const profileMenuRef = useRef<HTMLDivElement>(null)
  const notificationsRef = useRef<HTMLDivElement>(null)
  const { user } = useAuthStore()

  useEffect(() => {
    function handleClickOutside(event: MouseEvent) {
      if (profileMenuRef.current && !profileMenuRef.current.contains(event.target as Node)) {
        setShowProfileMenu(false)
      }
      if (notificationsRef.current && !notificationsRef.current.contains(event.target as Node)) {
        setShowNotifications(false)
      }
    }
    document.addEventListener('mousedown', handleClickOutside)
    return () => document.removeEventListener('mousedown', handleClickOutside)
  }, [])

  return (
    <header className="h-12 flex items-center justify-between px-4 border-b border-dark-border bg-dark-bgSecondary/80 backdrop-blur-md z-10">
      <div className="flex items-center gap-4">
        <button className="btn-ghost p-2 lg:hidden" aria-label="Open menu" onClick={() => setSidebarOpen(true)}>
          <Menu className="h-5 w-5" />
        </button>

        <div className="relative hidden sm:block">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-dark-textMuted" />
          <input
            type="search"
            placeholder="Search files, symbols, commands... (Ctrl+P)"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            className="input pl-10 w-96"
            aria-label="Search"
          />
          <kbd className="absolute right-3 top-1/2 -translate-y-1/2 px-1.5 py-0.5 text-xs text-dark-textMuted bg-dark-bgTertiary rounded">
            ⌘P
          </kbd>
        </div>
      </div>

      <div className="flex items-center gap-2">
        <button
          className="btn-ghost p-2 relative"
          onClick={() => setShowNotifications(!showNotifications)}
          aria-label="Notifications"
          aria-expanded={showNotifications}
        >
          <Bell className="h-5 w-5" />
          <span className="absolute top-1 right-1 h-2 w-2 rounded-full bg-red-500" />
        </button>

        <div className="relative" ref={notificationsRef}>
          {showNotifications && (
            <div className="dropdown w-72">
              <div className="px-3 py-2 border-b border-dark-border font-medium text-dark-text">
                Notifications
              </div>
              <div className="py-2">
                <p className="px-3 py-4 text-center text-dark-textMuted text-sm">No notifications</p>
              </div>
            </div>
          )}
        </div>

        <div className="divider-vertical h-6 mx-1" />

        <div className="relative" ref={profileMenuRef}>
          <button
            className="btn-ghost flex items-center gap-2 p-1.5"
            onClick={() => setShowProfileMenu(!showProfileMenu)}
            aria-label="User menu"
            aria-expanded={showProfileMenu}
            aria-haspopup="true"
          >
            <div className="avatar avatar-sm">
              {user?.username?.charAt(0).toUpperCase() || 'U'}
            </div>
            <span className="hidden sm:block text-sm font-medium text-dark-text truncate max-w-[120px]">
              {user?.username || 'User'}
            </span>
            <ChevronDown className="h-4 w-4 text-dark-textMuted" />
          </button>

          {showProfileMenu && (
            <div className="dropdown w-48">
              <div className="px-3 py-2 border-b border-dark-border">
                <p className="text-sm font-medium text-dark-text">{user?.username}</p>
                <p className="text-xs text-dark-textMuted truncate">{user?.email}</p>
              </div>
              <button className="dropdown-item w-full">
                <User className="h-4 w-4" />
                Profile
              </button>
              <button className="dropdown-item w-full" onClick={onLogout}>
                <LogOut className="h-4 w-4" />
                Sign out
              </button>
            </div>
          )}
        </div>
      </div>
    </header>
  )
}