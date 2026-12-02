import api from './api'

export const memoryService = {
  async list(params = {}) {
    const { data } = await api.get('/api/memory', { params })
    return data
  },

  async create(payload) {
    const { data } = await api.post('/api/memory', payload)
    return data
  },

  async remove(memoryId) {
    const { data } = await api.delete(`/api/memory/${memoryId}`)
    return data
  },
}
