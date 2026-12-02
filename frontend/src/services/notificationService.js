import api from './api'

export const notificationService = {
  async list() {
    const { data } = await api.get('/api/notifications')
    return data
  },

  async markRead(notificationId) {
    const { data } = await api.post(`/api/notifications/${notificationId}/read`)
    return data
  },

  async markAllRead() {
    const { data } = await api.post('/api/notifications/read-all')
    return data
  },

  async dismiss(notificationId) {
    const { data } = await api.delete(`/api/notifications/${notificationId}`)
    return data
  },

  async getDueReminders() {
    const { data } = await api.get('/api/reminders/due')
    return data
  },

  async markDesktopDelivered(notificationId) {
    const { data } = await api.post(`/api/notifications/${notificationId}/desktop-delivered`)
    return data
  },
}
