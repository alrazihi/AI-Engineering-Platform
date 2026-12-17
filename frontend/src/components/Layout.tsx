import { Outlet, useNavigate, Navigate } from 'react-router-dom'
import { useAuthStore } from '../store/authStore'
import { Sidebar } from './Sidebar'
import { Header } from './Header'

export function Layout() {
  const navigate = useNavigate()
  const { logout, isAuthenticated } = useAuthStore()

  const handleLogout = async () => {
    await logout()
    navigate('/login')
  }

  if (!isAuthenticated) {
    return <Navigate to="/login" replace />
  }

  return (
    <div className="flex h-screen w-screen bg-dark-bg overflow-hidden">
      <Sidebar />
      <div className="flex-1 flex flex-col overflow-hidden">
        <Header onLogout={handleLogout} />
        <main className="flex-1 overflow-auto">
          <Outlet />
        </main>
      </div>
    </div>
  )
}