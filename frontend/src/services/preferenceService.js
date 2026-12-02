import api from './api'

export const preferenceService = {
  async get() {
    const { data } = await api.get('/api/preferences')
    return data
  },

  async update(payload) {
    const { data } = await api.put('/api/preferences', payload)
    return data
  },
}
