import api from './api'

export const activityService = {
  async list(params = {}) {
    const { data } = await api.get('/api/activity', { params })
    return data
  },
}
