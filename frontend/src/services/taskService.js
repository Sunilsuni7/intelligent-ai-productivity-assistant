import api from './api'

/**
 * Prepared for Phase 6 FastAPI task CRUD endpoints (/api/tasks).
 */
export const taskService = {
  async list(params = {}) {
    const { data } = await api.get('/api/tasks', { params })
    return data
  },

  async create(payload) {
    const { data } = await api.post('/api/tasks', payload)
    return data
  },

  async update(taskId, payload) {
    const { data } = await api.put(`/api/tasks/${taskId}`, payload)
    return data
  },

  async remove(taskId) {
    const { data } = await api.delete(`/api/tasks/${taskId}`)
    return data
  },
}
