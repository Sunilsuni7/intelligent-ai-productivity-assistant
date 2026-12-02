import api from './api'

export const chatService = {
  async checkHealth() {
    const { data } = await api.get('/health')
    return data
  },

  async sendMessage({ message, source = 'text', sessionId = 'default' }) {
    const { data } = await api.post('/api/chat', {
      message,
      source,
      session_id: sessionId,
    })
    return data
  },

  async getHistory(sessionId = 'default') {
    const { data } = await api.get('/api/chat/history', {
      params: { session_id: sessionId },
    })
    return data
  },

  async clearHistory(sessionId = 'default') {
    const { data } = await api.delete('/api/chat/history', {
      params: { session_id: sessionId },
    })
    return data
  },

  async createSession({ id, title }) {
    const { data } = await api.post('/api/chat/sessions', { id, title })
    return data
  },
}
