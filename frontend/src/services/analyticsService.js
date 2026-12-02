import api from './api'

/**
 * Phase 9 FastAPI analytics endpoints (/api/analytics/*).
 */
export const analyticsService = {
  async getOverview() {
    const { data } = await api.get('/api/analytics/overview')
    return data
  },

  async getProductivity() {
    const { data } = await api.get('/api/analytics/productivity')
    return data
  },

  async getDashboard({ range = '7d', startDate = '', endDate = '' } = {}) {
    const params = { range }
    if (range === 'custom') {
      if (startDate) params.start_date = startDate
      if (endDate) params.end_date = endDate
    }
    const { data } = await api.get('/api/analytics/dashboard', { params })
    return data
  },
}
