import { create } from 'zustand'
import { persist } from 'zustand/middleware'
import { api } from '../services/api'

interface User {
  id: string
  email: string
  username: string
  full_name: string | null
  avatar_url: string | null
  role: string
  is_active: boolean
  is_verified: boolean
  mfa_enabled: boolean
  preferences: Record<string, unknown>
  created_at: string
  updated_at: string
}

interface AuthState {
  user: User | null
  accessToken: string | null
  refreshToken: string | null
  isAuthenticated: boolean
  isLoading: boolean
  error: string | null
  login: (email: string, password: string, rememberMe?: boolean) => Promise<void>
  register: (data: { email: string; username: string; password: string; full_name?: string }) => Promise<void>
  logout: () => Promise<void>
  refreshUser: () => Promise<void>
  setTokens: (access: string, refresh?: string) => void
  clearAuth: () => void
}

export const useAuthStore = create<AuthState>()(
  persist(
    (set, get) => ({
      user: null,
      accessToken: null,
      refreshToken: null,
      isAuthenticated: false,
      isLoading: false,
      error: null,

      setTokens: (access: string, refresh?: string) => {
        localStorage.setItem('access_token', access)
        if (refresh) {
          localStorage.setItem('refresh_token', refresh)
        }
        set({ accessToken: access, refreshToken: refresh ?? get().refreshToken })
      },

      login: async (email: string, password: string, rememberMe = false) => {
        set({ isLoading: true, error: null })
        try {
          const data = await api.login(email, password, rememberMe)
          get().setTokens(data.access_token, data.refresh_token)
          await get().refreshUser()
        } catch (error: unknown) {
          const message = error instanceof Error ? error.message : 'Login failed'
          set({ error: message })
          throw error
        } finally {
          set({ isLoading: false })
        }
      },

      register: async (data) => {
        set({ isLoading: true, error: null })
        try {
          const userData = await api.register(data)
          // After registration, log in automatically
          await get().login(data.email, data.password)
        } catch (error: unknown) {
          const message = error instanceof Error ? error.message : 'Registration failed'
          set({ error: message })
          throw error
        } finally {
          set({ isLoading: false })
        }
      },

      logout: async () => {
        set({ isLoading: true })
        try {
          await api.logout()
        } catch {
          // Ignore logout errors
        } finally {
          get().clearAuth()
          set({ isLoading: false })
        }
      },

      refreshUser: async () => {
        try {
          const user = await api.getCurrentUser()
          set({ user, isAuthenticated: true })
        } catch {
          get().clearAuth()
        }
      },

      clearAuth: () => {
        localStorage.removeItem('access_token')
        localStorage.removeItem('refresh_token')
        set({
          user: null,
          accessToken: null,
          refreshToken: null,
          isAuthenticated: false,
        })
      },
    }),
    {
      name: 'auth-storage',
      partialize: (state) => ({
        accessToken: state.accessToken,
        refreshToken: state.refreshToken,
      }),
      onRehydrateStorage: () => (state) => {
        if (state?.accessToken) {
          state.refreshUser()
        }
      },
    }
  )
)