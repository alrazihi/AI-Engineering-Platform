import { useEffect } from 'react'
import { useAuthStore } from '../store/authStore'

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const refreshUser = useAuthStore((state) => state.refreshUser)
  const accessToken = useAuthStore((state) => state.accessToken)

  useEffect(() => {
    if (accessToken) {
      refreshUser()
    }
  }, [accessToken, refreshUser])

  return <>{children}</>
}