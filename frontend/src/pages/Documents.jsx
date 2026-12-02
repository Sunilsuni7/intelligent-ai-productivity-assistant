import { useState, useEffect, useCallback } from 'react'
import { FileText, Upload, Sparkles, Send, Trash2, ListChecks, CheckCircle2, Layers } from 'lucide-react'
import EmptyState from '../components/EmptyState'
import ErrorState from '../components/ErrorState'
import LoadingSpinner from '../components/LoadingSpinner'
import ConfirmationDialog from '../components/ConfirmationDialog'
import { documentService } from '../services/documentService'

const ALLOWED_EXTENSIONS = ['.pdf', '.docx', '.txt']
const MAX_FILE_SIZE_BYTES = 10 * 1024 * 1024

function formatFileSize(bytes) {
  if (bytes == null) return '—'
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`
}

export default function Documents() {
  const [documents, setDocuments] = useState([])
  const [selectedDoc, setSelectedDoc] = useState(null)
  const [selectedDocIds, setSelectedDocIds] = useState([])
  const [summary, setSummary] = useState('')
  const [keyPoints, setKeyPoints] = useState('')
  const [question, setQuestion] = useState('')
  const [qaHistory, setQaHistory] = useState([])
  const [isLoadingList, setIsLoadingList] = useState(false)
  const [isUploading, setIsUploading] = useState(false)
  const [isProcessing, setIsProcessing] = useState(false)
  const [isDragging, setIsDragging] = useState(false)
  const [error, setError] = useState(null)
  const [successMsg, setSuccessMsg] = useState(null)
  const [docPendingDelete, setDocPendingDelete] = useState(null)

  const loadDocuments = useCallback(async () => {
    setIsLoadingList(true)
    try {
      const list = await documentService.list()
      setDocuments(Array.isArray(list) ? list : [])
    } catch (err) {
      setError(err.message || 'Unable to fetch documents from backend.')
    } finally {
      setIsLoadingList(false)
    }
  }, [])

  useEffect(() => {
    loadDocuments()
  }, [loadDocuments])

  const validateFile = (file) => {
    if (!file) return 'No file selected.'
    if (file.size === 0) return 'File is empty. Please upload a non-empty PDF, DOCX, or TXT file.'
    const lower = file.name.toLowerCase()
    const validExt = ALLOWED_EXTENSIONS.some((ext) => lower.endsWith(ext))
    if (!validExt) {
      return 'Unsupported file type. Please upload PDF, DOCX, or TXT files only.'
    }
    if (file.size > MAX_FILE_SIZE_BYTES) {
      return 'File exceeds the 10 MB size limit.'
    }
    return null
  }

  const processUpload = async (file) => {
    const validationError = validateFile(file)
    if (validationError) {
      setSuccessMsg(null)
      setError(validationError)
      return
    }

    setError(null)
    setSuccessMsg(null)
    setIsUploading(true)
    try {
      const uploaded = await documentService.upload(file)
      setDocuments((prev) => [uploaded, ...prev])
      setSelectedDoc(uploaded)
      setSelectedDocIds([uploaded.id])
      setSummary(uploaded.summary || '')
      setKeyPoints(uploaded.key_points || '')
      setQaHistory([])
      setSuccessMsg(`"${uploaded.filename}" uploaded and indexed successfully.`)
    } catch (err) {
      setError(err.message || 'Failed to upload document.')
    } finally {
      setIsUploading(false)
    }
  }

  const handleFileChange = async (e) => {
    const file = e.target.files?.[0]
    e.target.value = ''
    if (!file) return
    await processUpload(file)
  }

  const handleDrop = async (e) => {
    e.preventDefault()
    setIsDragging(false)
    const file = e.dataTransfer?.files?.[0]
    if (file) {
      await processUpload(file)
    }
  }

  const handleSelectDoc = (doc) => {
    setSelectedDoc(doc)
    setSummary(doc.summary || '')
    setKeyPoints(doc.key_points || '')
    setQaHistory([])
    setError(null)
  }

  const toggleMultiSelect = (docId) => {
    setSelectedDocIds((prev) =>
      prev.includes(docId) ? prev.filter((id) => id !== docId) : [...prev, docId]
    )
  }

  const handleSummarize = async () => {
    if (!selectedDoc) return
    setError(null)
    setSuccessMsg(null)
    setIsProcessing(true)
    try {
      const res = await documentService.summarize(selectedDoc.id)
      const nextSummary = res.summary || ''
      setSummary(nextSummary)
      setDocuments((prev) =>
        prev.map((d) => (d.id === selectedDoc.id ? { ...d, summary: nextSummary } : d))
      )
      setSelectedDoc((prev) => (prev ? { ...prev, summary: nextSummary } : prev))
    } catch (err) {
      setError(err.message || 'Unable to summarize document.')
    } finally {
      setIsProcessing(false)
    }
  }

  const handleExtractKeyPoints = async () => {
    if (!selectedDoc) return
    setError(null)
    setSuccessMsg(null)
    setIsProcessing(true)
    try {
      const res = await documentService.extractKeyPoints(selectedDoc.id)
      const nextKp = res.key_points || ''
      setKeyPoints(nextKp)
      setDocuments((prev) =>
        prev.map((d) => (d.id === selectedDoc.id ? { ...d, key_points: nextKp } : d))
      )
      setSelectedDoc((prev) => (prev ? { ...prev, key_points: nextKp } : prev))
    } catch (err) {
      setError(err.message || 'Unable to extract key points.')
    } finally {
      setIsProcessing(false)
    }
  }

  const handleAsk = async (e) => {
    e.preventDefault()
    const trimmedQ = question.trim()
    if (!trimmedQ || (!selectedDoc && selectedDocIds.length === 0)) return
    setError(null)
    setIsProcessing(true)
    try {
      let res
      if (selectedDocIds.length > 1) {
        res = await documentService.askMulti(selectedDocIds, trimmedQ)
      } else {
        const targetId = selectedDoc?.id || selectedDocIds[0]
        res = await documentService.ask(targetId, trimmedQ)
      }
      setQaHistory((prev) => [
        ...prev,
        {
          q: trimmedQ,
          a: res.answer || 'No answer returned.',
          references: Array.isArray(res.references) ? res.references : [],
        },
      ])
      setQuestion('')
    } catch (err) {
      setError(err.message || 'Unable to query document.')
    } finally {
      setIsProcessing(false)
    }
  }

  const confirmDelete = async () => {
    if (!docPendingDelete) return
    const docId = docPendingDelete.id
    const fname = docPendingDelete.filename
    setDocPendingDelete(null)
    setError(null)
    try {
      await documentService.remove(docId)
      setDocuments((prev) => prev.filter((d) => d.id !== docId))
      setSelectedDocIds((prev) => prev.filter((id) => id !== docId))
      if (selectedDoc?.id === docId) {
        setSelectedDoc(null)
        setSummary('')
        setKeyPoints('')
        setQaHistory([])
      }
      setSuccessMsg(`Deleted "${fname}".`)
    } catch (err) {
      setError(err.message || 'Failed to delete document.')
    }
  }

  const canAsk = Boolean(question.trim() && (selectedDoc || selectedDocIds.length > 0) && !isProcessing)

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-lg font-semibold text-[#F5F5F7]">Document Intelligence</h2>
        <p className="text-xs text-[#969EAD]">
          Upload PDF, DOCX, or TXT files for secure indexing, summaries, key-point extraction, and grounded Q&A.
        </p>
      </div>

      <label
        onDragOver={(e) => {
          e.preventDefault()
          setIsDragging(true)
        }}
        onDragLeave={() => setIsDragging(false)}
        onDrop={handleDrop}
        className={`flex cursor-pointer flex-col items-center justify-center rounded-xl border border-dashed px-6 py-8 text-center transition ${
          isDragging
            ? 'border-[#8B7CFF] bg-[#8B7CFF]/10'
            : 'border-[#252C3A] bg-[#151A24] hover:border-[#8B7CFF]'
        }`}
      >
        <div className="mb-3 flex h-11 w-11 items-center justify-center rounded-xl border border-[#8B7CFF]/30 bg-[#8B7CFF]/10 text-[#8B7CFF]">
          <Upload className="h-5 w-5" />
        </div>
        <p className="text-sm font-medium text-[#F5F5F7]">
          {isUploading
            ? 'Uploading & indexing document...'
            : 'Drag & drop or click to select a PDF, DOCX, or TXT file'}
        </p>
        <p className="mt-1 text-xs text-[#969EAD]">Maximum file size: 10 MB</p>
        <input
          type="file"
          accept=".pdf,.docx,.txt"
          onChange={handleFileChange}
          disabled={isUploading}
          className="hidden"
        />
      </label>

      {successMsg && (
        <div className="flex items-center gap-2 rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-4 py-2.5 text-xs text-emerald-300">
          <CheckCircle2 className="h-4 w-4 shrink-0" />
          <span>{successMsg}</span>
        </div>
      )}

      {error && (
        <ErrorState
          title="Document Operation Error"
          message={error}
          onRetry={() => setError(null)}
        />
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="rounded-xl border border-[#252C3A] bg-[#151A24] p-5 lg:col-span-1">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold text-[#F5F5F7]">Uploaded Documents</h3>
            {selectedDocIds.length > 1 && (
              <span className="inline-flex items-center gap-1 rounded-full border border-[#8B7CFF]/40 bg-[#8B7CFF]/15 px-2 py-0.5 text-[10px] font-medium text-[#8B7CFF]">
                <Layers className="h-3 w-3" />
                {selectedDocIds.length} selected
              </span>
            )}
          </div>
          <div className="mt-4 space-y-2">
            {isLoadingList ? (
              <LoadingSpinner label="Loading documents..." />
            ) : documents.length === 0 ? (
              <EmptyState
                icon={FileText}
                title="No documents indexed"
                description="Uploaded documents from the backend will appear here."
                className="py-8"
              />
            ) : (
              documents.map((doc) => {
                const isChecked = selectedDocIds.includes(doc.id)
                const uploadedDate = doc.indexed_at
                  ? new Date(doc.indexed_at).toLocaleDateString()
                  : ''
                return (
                  <div
                    key={doc.id}
                    className={`flex items-start justify-between gap-2 rounded-lg border px-3 py-2.5 text-xs transition ${
                      selectedDoc?.id === doc.id
                        ? 'border-[#8B7CFF]/40 bg-[#8B7CFF]/12 text-[#F5F5F7]'
                        : 'border-[#252C3A] bg-[#10131B] text-[#969EAD] hover:text-[#F5F5F7]'
                    }`}
                  >
                    <input
                      type="checkbox"
                      checked={isChecked}
                      onChange={() => toggleMultiSelect(doc.id)}
                      aria-label={`Select ${doc.filename} for multi-document Q&A`}
                      className="mt-1 h-3.5 w-3.5 rounded border-[#252C3A] accent-[#8B7CFF]"
                    />
                    <button
                      type="button"
                      onClick={() => handleSelectDoc(doc)}
                      className="min-w-0 flex-1 text-left"
                    >
                      <p className="truncate font-medium text-[#F5F5F7]">{doc.filename}</p>
                      <p className="mt-0.5 font-mono text-[10px] text-[#969EAD]">
                        {doc.file_type?.toUpperCase()} • {formatFileSize(doc.file_size)}
                        {uploadedDate ? ` • ${uploadedDate}` : ''} • {doc.status}
                      </p>
                    </button>
                    <button
                      type="button"
                      onClick={() => setDocPendingDelete(doc)}
                      aria-label={`Delete ${doc.filename}`}
                      className="mt-0.5 text-[#969EAD] hover:text-rose-400"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                )
              })
            )}
          </div>
        </div>

        <div className="space-y-4 rounded-xl border border-[#252C3A] bg-[#151A24] p-5 lg:col-span-2">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="text-sm font-semibold text-[#F5F5F7]">
              Summary, Key Points & Question Answering
            </h3>
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={handleSummarize}
                disabled={!selectedDoc || isProcessing}
                className="inline-flex items-center gap-1.5 rounded-lg bg-[#8B7CFF] px-3 py-1.5 text-xs font-medium text-white transition hover:bg-[#7A69F5] disabled:cursor-not-allowed disabled:opacity-40"
              >
                <Sparkles className="h-3.5 w-3.5" />
                Summarize
              </button>
              <button
                type="button"
                onClick={handleExtractKeyPoints}
                disabled={!selectedDoc || isProcessing}
                className="inline-flex items-center gap-1.5 rounded-lg border border-[#252C3A] bg-[#10131B] px-3 py-1.5 text-xs font-medium text-[#F5F5F7] transition hover:border-[#8B7CFF] disabled:cursor-not-allowed disabled:opacity-40"
              >
                <ListChecks className="h-3.5 w-3.5 text-[#6EA8FE]" />
                Key Points
              </button>
            </div>
          </div>

          {isProcessing && <LoadingSpinner label="Processing document..." />}

          {summary ? (
            <div className="space-y-1">
              <p className="text-[11px] font-medium uppercase tracking-wider text-[#969EAD]">Summary</p>
              <div className="whitespace-pre-wrap rounded-lg border border-[#252C3A] bg-[#10131B] p-4 text-xs leading-relaxed text-[#F5F5F7]">
                {summary}
              </div>
            </div>
          ) : (
            !keyPoints && (
              <p className="text-xs text-[#969EAD]">
                Select an uploaded document to generate a summary, extract key points, or ask grounded questions.
              </p>
            )
          )}

          {keyPoints && (
            <div className="space-y-1">
              <p className="text-[11px] font-medium uppercase tracking-wider text-[#969EAD]">Key Points</p>
              <div className="whitespace-pre-wrap rounded-lg border border-[#252C3A] bg-[#10131B] p-4 text-xs leading-relaxed text-[#F5F5F7]">
                {keyPoints}
              </div>
            </div>
          )}

          {qaHistory.length > 0 && (
            <div className="space-y-2.5">
              {qaHistory.map((item, idx) => (
                <div
                  key={idx}
                  className="rounded-lg border border-[#252C3A] bg-[#10131B] p-3 text-xs"
                >
                  <p className="font-medium text-[#6EA8FE]">Q: {item.q}</p>
                  <p className="mt-1 whitespace-pre-wrap text-[#F5F5F7]">A: {item.a}</p>
                  {item.references?.length > 0 && (
                    <p className="mt-2 font-mono text-[10px] text-[#969EAD]">
                      Sources: {item.references.join(' | ')}
                    </p>
                  )}
                </div>
              ))}
            </div>
          )}

          <form onSubmit={handleAsk} className="flex gap-2 pt-2">
            <input
              type="text"
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              disabled={(!selectedDoc && selectedDocIds.length === 0) || isProcessing}
              placeholder={
                selectedDocIds.length > 1
                  ? `Ask a question across ${selectedDocIds.length} selected documents...`
                  : selectedDoc
                  ? `Ask a question about ${selectedDoc.filename}...`
                  : 'Upload and select a document first...'
              }
              className="w-full rounded-lg border border-[#252C3A] bg-[#10131B] px-3 py-2 text-xs text-[#F5F5F7] placeholder:text-[#969EAD] focus:border-[#8B7CFF] focus:outline-none disabled:opacity-50"
            />
            <button
              type="submit"
              disabled={!canAsk}
              className="inline-flex items-center gap-1.5 rounded-lg border border-[#252C3A] bg-[#10131B] px-4 py-2 text-xs font-medium text-[#F5F5F7] transition hover:border-[#8B7CFF] disabled:opacity-40"
            >
              <Send className="h-3.5 w-3.5" />
              Ask
            </button>
          </form>
        </div>
      </div>

      <ConfirmationDialog
        isOpen={Boolean(docPendingDelete)}
        onClose={() => setDocPendingDelete(null)}
        onConfirm={confirmDelete}
        variant="danger"
        title="Delete Document"
        message={
          docPendingDelete
            ? `Are you sure you want to permanently delete "${docPendingDelete.filename}" and all of its indexed chunks?`
            : ''
        }
        confirmLabel="Delete Document"
        cancelLabel="Cancel"
      />
    </div>
  )
}
