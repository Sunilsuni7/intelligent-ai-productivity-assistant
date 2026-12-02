import api from './api'

export const calendarService = {
  async getItems({ startDate, endDate } = {}) {
    const params = {}
    if (startDate) params.start_date = startDate
    if (endDate) params.end_date = endDate
    const { data } = await api.get('/api/calendar', { params })
    return data
  },
}
