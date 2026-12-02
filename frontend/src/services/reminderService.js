import api from './api'

/**
 * Prepared for Phase 6 FastAPI reminder CRUD endpoints (/api/reminders).
 */
export const reminderService = {
  async list(params = {}) {
    const { data } = await api.get('/api/reminders', { params })
    return data
  },

  async create(payload) {
    const { data } = await api.post('/api/reminders', payload)
    return data
  },

  async update(reminderId, payload) {
    const { data } = await api.put(`/api/reminders/${reminderId}`, payload)
    return data
  },

  async remove(reminderId) {
    const { data } = await api.delete(`/api/reminders/${reminderId}`)
    return data
  },
}
