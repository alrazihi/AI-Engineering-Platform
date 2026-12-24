import { useState } from 'react'
import { Outlet, useNavigate, Navigate, useLocation } from 'react-router-dom'
import { useAuthStore } from '../store/authStore'
import { Sidebar } from './Sidebar'
import { Header } from './Header'

export function Layout() {
  const navigate = useNavigate()
  const location = useLocation()
  const { logout, isAuthenticated } = useAuthStore()

  const [sidebarOpen, setSidebarOpen] = useState(false)

  const handleLogout = async () => {
    await logout()
    navigate('/login')
  }

  if (!isAuthenticated) {
    return <Navigate to="/login" replace />
  }

  return (
    <div className="flex h-screen w-screen bg-dark-bg overflow-hidden">
      <Sidebar open={sidebarOpen} setOpen={setSidebarOpen} />
      <div className="flex-1 flex flex-col overflow-hidden">
        <Header onLogout={handleLogout} setSidebarOpen={setSidebarOpen} />
        <main className="flex-1 overflow-auto panel-overflow smooth-scroll">
          <div className="page-enter" key={location.pathname}>
            <Outlet />
          </div>
        </main>
      </div>
    </div>
  )
}
