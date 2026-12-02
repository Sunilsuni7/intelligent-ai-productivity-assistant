import api from './api'

/**
 * Phase 7 FastAPI document endpoints (/api/documents).
 * Uploads, summarization, key-point extraction, and Q&A use backend processing.
 */
export const documentService = {
  async list() {
    const { data } = await api.get('/api/documents')
    return data
  },

  async upload(file) {
    const formData = new FormData()
    formData.append('file', file)
    const { data } = await api.post('/api/documents/upload', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
    return data
  },

  async summarize(documentId) {
    const { data } = await api.post(`/api/documents/${documentId}/summarize`)
    return data
  },

  async extractKeyPoints(documentId) {
    const { data } = await api.post(`/api/documents/${documentId}/key-points`)
    return data
  },

  async ask(documentId, question) {
    const { data } = await api.post(`/api/documents/${documentId}/ask`, {
      question,
    })
    return data
  },

  async askMulti(documentIds, question) {
    const { data } = await api.post('/api/documents/ask-multi', {
      document_ids: documentIds,
      question,
    })
    return data
  },

  async remove(documentId) {
    const { data } = await api.delete(`/api/documents/${documentId}`)
    return data
  },
}
