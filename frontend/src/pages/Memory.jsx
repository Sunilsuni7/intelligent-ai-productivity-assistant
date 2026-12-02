import { useState, useMemo } from 'react'
import { Brain, Plus, Search, Trash2 } from 'lucide-react'
import ConfirmationDialog from '../components/ConfirmationDialog'
import EmptyState from '../components/EmptyState'
import ErrorState from '../components/ErrorState'
import { memoryService } from '../services/memoryService'
import { useApp } from '../context/AppContext'

const CATEGORIES = ['preference', 'work', 'personal', 'system', 'general']

export default function Memory() {
  const { memories, refreshMemories, refreshAnalytics, activeConversationId } = useApp()

  const [content, setContent] = useState('')
  const [category, setCategory] = useState('preference')
  const [importance, setImportance] = useState('medium')
  const [search, setSearch] = useState('')
  const [categoryFilter, setCategoryFilter] = useState('all')
  const [formError, setFormError] = useState('')
  const [apiError, setApiError] = useState(null)
  const [isSaving, setIsSaving] = useState(false)
  const [memoryToDelete, setMemoryToDelete] = useState(null)

  const filtered = useMemo(() => {
    return memories.filter((m) => {
      const matchesSearch = m.content.toLowerCase().includes(search.toLowerCase())
      const matchesCat = categoryFilter === 'all' || m.category === categoryFilter
      return matchesSearch && matchesCat
    })
  }, [memories, search, categoryFilter])

  const handleAdd = async (e) => {
    e.preventDefault()
    const trimmed = content.trim()
    if (!trimmed) {
      setFormError('Memory content cannot be empty.')
      return
    }
    if (/(password|api_key|secret|token)\s*[:=]/i.test(trimmed)) {
      setFormError('Sensitive credentials cannot be stored in Personal Memory.')
      return
    }

    setFormError('')
    setApiError(null)
    setIsSaving(true)
    try {
      await memoryService.create({
        content: trimmed,
        category,
        importance,
        session_id: activeConversationId,
      })
      await Promise.all([refreshMemories(), refreshAnalytics()])
      setContent('')
    } catch (err) {
      setFormError(err.message || 'Failed to save memory.')
    } finally {
      setIsSaving(false)
    }
  }

  const confirmDelete = async () => {
    if (!memoryToDelete) return
    setApiError(null)
    try {
      await memoryService.remove(memoryToDelete.id)
      await Promise.all([refreshMemories(), refreshAnalytics()])
      setMemoryToDelete(null)
    } catch (err) {
      setApiError(err.message || 'Failed to delete memory.')
      setMemoryToDelete(null)
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-lg font-semibold text-[#F5F5F7]">Personal Memory</h2>
        <p className="text-xs text-[#969EAD]">
          Context facts and preferences recalled by your AI assistant across conversations.
        </p>
      </div>

      {apiError && (
        <ErrorState title="Memory Operation Failed" message={apiError} onRetry={() => setApiError(null)} />
      )}

      <form onSubmit={handleAdd} className="rounded-xl border border-[#252C3A] bg-[#151A24] p-5">
        <h3 className="text-sm font-semibold text-[#F5F5F7]">Add Memory</h3>
        {formError && (
          <p className="mt-2 rounded-lg border border-rose-500/30 bg-rose-500/10 px-3 py-2 text-xs text-rose-300">
            {formError}
          </p>
        )}

        <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-4">
          <input
            type="text"
            value={content}
            onChange={(e) => setContent(e.target.value)}
            placeholder="e.g., I prefer concise technical explanations..."
            className="rounded-lg border border-[#252C3A] bg-[#10131B] px-3 py-2 text-xs text-[#F5F5F7] placeholder:text-[#969EAD] focus:border-[#8B7CFF] focus:outline-none sm:col-span-2"
          />

          <select
            aria-label="Memory category"
            value={category}
            onChange={(e) => setCategory(e.target.value)}
            className="rounded-lg border border-[#252C3A] bg-[#10131B] px-3 py-2 text-xs capitalize text-[#F5F5F7] focus:border-[#8B7CFF] focus:outline-none"
          >
            {CATEGORIES.map((cat) => (
              <option key={cat} value={cat}>
                {cat}
              </option>
            ))}
          </select>

          <div className="flex gap-2">
            <select
              aria-label="Memory importance"
              value={importance}
              onChange={(e) => setImportance(e.target.value)}
              className="w-full rounded-lg border border-[#252C3A] bg-[#10131B] px-3 py-2 text-xs capitalize text-[#F5F5F7] focus:border-[#8B7CFF] focus:outline-none"
            >
              <option value="high">High</option>
              <option value="medium">Medium</option>
              <option value="low">Low</option>
            </select>

            <button
              type="submit"
              disabled={isSaving}
              className="inline-flex shrink-0 items-center gap-1.5 rounded-lg bg-[#8B7CFF] px-4 py-2 text-xs font-medium text-white transition hover:bg-[#7A69F5] disabled:opacity-50"
            >
              <Plus className="h-3.5 w-3.5" />
              Save
            </button>
          </div>
        </div>
      </form>

      <div className="grid grid-cols-1 gap-3 rounded-xl border border-[#252C3A] bg-[#151A24] p-4 sm:grid-cols-3">
        <div className="relative sm:col-span-2">
          <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-[#969EAD]" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search saved memories..."
            className="w-full rounded-lg border border-[#252C3A] bg-[#10131B] py-2 pl-9 pr-3 text-xs text-[#F5F5F7] placeholder:text-[#969EAD] focus:border-[#8B7CFF] focus:outline-none"
          />
        </div>
        <select
          aria-label="Filter memory category"
          value={categoryFilter}
          onChange={(e) => setCategoryFilter(e.target.value)}
          className="rounded-lg border border-[#252C3A] bg-[#10131B] px-3 py-2 text-xs capitalize text-[#F5F5F7] focus:border-[#8B7CFF] focus:outline-none"
        >
          <option value="all">All Categories</option>
          {CATEGORIES.map((cat) => (
            <option key={cat} value={cat}>
              {cat}
            </option>
          ))}
        </select>
      </div>

      <div className="space-y-3">
        {filtered.length === 0 ? (
          <EmptyState
            icon={Brain}
            title="No memories found"
            description="Save preferences or context facts above to personalize assistant responses."
          />
        ) : (
          filtered.map((mem) => (
            <div
              key={mem.id}
              className="flex items-center justify-between gap-4 rounded-xl border border-[#252C3A] bg-[#151A24] p-4"
            >
              <div className="space-y-1.5">
                <p className="text-sm text-[#F5F5F7]">{mem.content}</p>
                <div className="flex items-center gap-2 font-mono text-[11px] text-[#969EAD]">
                  <span className="rounded border border-[#252C3A] bg-[#10131B] px-2 py-0.5 capitalize text-[#6EA8FE]">
                    {mem.category}
                  </span>
                  <span className="capitalize">Importance: {mem.importance}</span>
                </div>
              </div>

              <button
                type="button"
                onClick={() => setMemoryToDelete(mem)}
                aria-label="Delete memory"
                className="rounded-lg border border-[#252C3A] bg-[#10131B] p-2 text-[#969EAD] transition hover:border-rose-500/50 hover:text-rose-400"
              >
                <Trash2 className="h-3.5 w-3.5" />
              </button>
            </div>
          ))
        )}
      </div>

      <ConfirmationDialog
        isOpen={Boolean(memoryToDelete)}
        onClose={() => setMemoryToDelete(null)}
        onConfirm={confirmDelete}
        title="Delete Memory"
        message="Remove this memory from your assistant's persistent context?"
        confirmLabel="Delete"
      />
    </div>
  )
}
