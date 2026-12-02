import axios from 'axios'

export const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'

const TOKEN_STORAGE_KEY = 'assistant_auth_token'
let currentSessionId = 'default'
let onUnauthorizedCallback = null

export function setApiSessionId(sessionId) {
  currentSessionId = sessionId || 'default'
}

export function getApiSessionId() {
  return currentSessionId
}

export function getStoredToken() {
  try {
    return sessionStorage.getItem(TOKEN_STORAGE_KEY) || ''
  } catch {
    return ''
  }
}

export function setStoredToken(token) {
  try {
    if (token) {
      sessionStorage.setItem(TOKEN_STORAGE_KEY, token)
    } else {
      sessionStorage.removeItem(TOKEN_STORAGE_KEY)
    }
  } catch {
    // Ignore storage errors in restricted environments
  }
}

export function setOnUnauthorized(cb) {
  onUnauthorizedCallback = cb
}

const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: 45000,
  headers: {
    'Content-Type': 'application/json',
  },
})

api.interceptors.request.use((config) => {
  config.headers = config.headers || {}
  if (!config.headers['X-Session-Id']) {
    config.headers['X-Session-Id'] = currentSessionId
  }
  const token = getStoredToken()
  if (token && !config.headers.Authorization) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

api.interceptors.response.use(
  (response) => response,
  (error) => {
    const status = error?.response?.status || 0
    if (status === 401 && onUnauthorizedCallback) {
      const url = error?.config?.url || ''
      if (!url.includes('/api/auth/login') && !url.includes('/api/auth/register')) {
        onUnauthorizedCallback()
      }
    }

    const detail = error?.response?.data?.detail
    let message = error?.response?.data?.message || error?.message || 'Unable to reach backend server.'
    if (typeof detail === 'string') {
      message = detail
    } else if (Array.isArray(detail) && detail.length > 0) {
      message = detail.map((d) => d.msg || String(d)).join(' ')
    }

    return Promise.reject({
      status,
      message,
      raw: error,
    })
  }
)

export default api
