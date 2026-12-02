import { createContext, useContext, useState, useEffect, useCallback } from 'react'
import { authService } from '../services/authService'
import { getStoredToken, setStoredToken, setOnUnauthorized } from '../services/api'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [token, setToken] = useState(() => getStoredToken())
  const [authLoading, setAuthLoading] = useState(Boolean(getStoredToken()))

  const clearSession = useCallback(() => {
    setStoredToken('')
    setToken('')
    setUser(null)
  }, [])

  useEffect(() => {
    setOnUnauthorized(() => {
      clearSession()
    })
    return () => setOnUnauthorized(null)
  }, [clearSession])

  useEffect(() => {
    let cancelled = false
    async function verifyToken() {
      if (!token) {
        setAuthLoading(false)
        return
      }
      try {
        const me = await authService.getMe()
        if (!cancelled) {
          setUser(me)
        }
      } catch {
        if (!cancelled) {
          clearSession()
        }
      } finally {
        if (!cancelled) {
          setAuthLoading(false)
        }
      }
    }
    verifyToken()
    return () => {
      cancelled = true
    }
  }, [token, clearSession])

  const login = async ({ email, password }) => {
    const res = await authService.login({ email, password })
    setStoredToken(res.access_token)
    setToken(res.access_token)
    setUser(res.user)
    return res.user
  }

  const register = async ({ full_name, email, password, confirm_password }) => {
    const res = await authService.register({
      full_name,
      email,
      password,
      confirm_password,
    })
    setStoredToken(res.access_token)
    setToken(res.access_token)
    setUser(res.user)
    return res.user
  }

  const logout = async () => {
    try {
      if (getStoredToken()) {
        await authService.logout()
      }
    } catch {
      // Clear local auth even if token already expired
    } finally {
      clearSession()
    }
  }

  return (
    <AuthContext.Provider
      value={{
        user,
        token,
        authLoading,
        isAuthenticated: Boolean(user && token),
        login,
        register,
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  const ctx = useContext(AuthContext)
  if (!ctx) {
    throw new Error('useAuth must be used inside AuthProvider')
  }
  return ctx
}
