import api from './api'

/**
 * Auth service prepared for Phase 4 JWT backend endpoints.
 * Phase 2 runs in local session mode until /api/auth/* is added in Phase 4.
 */
export const authService = {
  async register(payload) {
    const { data } = await api.post('/api/auth/register', payload)
    return data
  },

  async login(payload) {
    const { data } = await api.post('/api/auth/login', payload)
    return data
  },

  async logout() {
    const { data } = await api.post('/api/auth/logout')
    return data
  },

  async getMe() {
    const { data } = await api.get('/api/auth/me')
    return data
  },
}
