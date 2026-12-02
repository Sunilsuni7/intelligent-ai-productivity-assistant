import api from './api'

export const pcMonitorService = {
  async getStatus() {
    const { data } = await api.get('/api/pc/status')
    return data
  },

  async connect() {
    const { data } = await api.post('/api/pc/agent/connect')
    return data
  },

  async disconnect() {
    const { data } = await api.post('/api/pc/agent/disconnect')
    return data
  },

  async getMetrics() {
    const { data } = await api.get('/api/pc/metrics')
    return data
  },

  async getProcesses({ search = '', sortBy = 'cpu', limit = 50 } = {}) {
    const { data } = await api.get('/api/pc/processes', {
      params: { search, sort_by: sortBy, limit },
    })
    return data
  },

  async executeAction({ action, params = {}, confirm = false }) {
    const { data } = await api.post('/api/pc/actions/execute', {
      action,
      params,
      confirm,
    })
    return data
  },

  async terminateProcess({ pid, processName, confirm }) {
    const { data } = await api.post('/api/pc/processes/terminate', {
      pid,
      process_name: processName,
      confirm,
    })
    return data
  },
}
