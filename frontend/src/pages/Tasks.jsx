import { useState, useMemo } from 'react'
import { Plus, Search, CheckSquare } from 'lucide-react'
import TaskCard from '../components/TaskCard'
import Modal from '../components/Modal'
import ConfirmationDialog from '../components/ConfirmationDialog'
import EmptyState from '../components/EmptyState'
import ErrorState from '../components/ErrorState'
import { taskService } from '../services/taskService'
import { useApp } from '../context/AppContext'

const EMPTY_FORM = {
  title: '',
  description: '',
  priority: 'medium',
  status: 'pending',
  dueDate: '',
  dueTime: '',
  category: 'General',
}

const PRIO_WEIGHT = { urgent: 0, high: 1, medium: 2, low: 3 }

export default function Tasks() {
  const { tasks, refreshTasks, refreshAnalytics, refreshNotifications, activeConversationId } = useApp()

  const [search, setSearch] = useState('')
  const [statusFilter, setStatusFilter] = useState('all')
  const [priorityFilter, setPriorityFilter] = useState('all')
  const [categoryFilter, setCategoryFilter] = useState('all')
  const [sortBy, setSortBy] = useState('created_at')

  const [isModalOpen, setIsModalOpen] = useState(false)
  const [editingTask, setEditingTask] = useState(null)
  const [form, setForm] = useState(EMPTY_FORM)
  const [formError, setFormError] = useState('')
  const [apiError, setApiError] = useState(null)
  const [isSaving, setIsSaving] = useState(false)
  const [taskToDelete, setTaskToDelete] = useState(null)

  const categories = useMemo(() => {
    const set = new Set(tasks.map((t) => t.category || 'General'))
    return ['all', ...Array.from(set)]
  }, [tasks])

  const filteredTasks = useMemo(() => {
    const todayStr = new Date().toISOString().slice(0, 10)
    const filtered = tasks.filter((t) => {
      const matchesSearch =
        t.title.toLowerCase().includes(search.toLowerCase()) ||
        (t.description || '').toLowerCase().includes(search.toLowerCase()) ||
        (t.category || '').toLowerCase().includes(search.toLowerCase())
      const matchesStatus =
        statusFilter === 'all'
          ? true
          : statusFilter === 'overdue'
          ? t.status !== 'completed' && Boolean(t.dueDate) && t.dueDate < todayStr
          : t.status === statusFilter
      const matchesPriority = priorityFilter === 'all' || t.priority === priorityFilter
      const matchesCategory = categoryFilter === 'all' || (t.category || 'General') === categoryFilter
      return matchesSearch && matchesStatus && matchesPriority && matchesCategory
    })

    return [...filtered].sort((a, b) => {
      if (sortBy === 'priority') {
        return (PRIO_WEIGHT[a.priority] ?? 2) - (PRIO_WEIGHT[b.priority] ?? 2)
      }
      if (sortBy === 'deadline') {
        const da = a.dueDate || '9999-12-31'
        const db = b.dueDate || '9999-12-31'
        return da.localeCompare(db)
      }
      return b.id - a.id
    })
  }, [tasks, search, statusFilter, priorityFilter, categoryFilter, sortBy])

  const openCreateModal = () => {
    setEditingTask(null)
    setForm(EMPTY_FORM)
    setFormError('')
    setIsModalOpen(true)
  }

  const openEditModal = (task) => {
    setEditingTask(task)
    setForm({
      title: task.title,
      description: task.description || '',
      priority: task.priority || 'medium',
      status: task.status || 'pending',
      dueDate: task.dueDate || '',
      dueTime: task.dueTime || '',
      category: task.category || 'General',
    })
    setFormError('')
    setIsModalOpen(true)
  }

  const handleSave = async (e) => {
    e.preventDefault()
    if (!form.title.trim()) {
      setFormError('Task title is required.')
      return
    }

    setIsSaving(true)
    setFormError('')
    setApiError(null)
    try {
      const payload = {
        title: form.title.trim(),
        description: form.description.trim() || null,
        priority: form.priority,
        status: form.status,
        due_date: form.dueDate || null,
        due_time: form.dueTime || null,
        category: form.category.trim() || 'General',
        session_id: activeConversationId,
      }
      if (editingTask) {
        await taskService.update(editingTask.id, payload)
      } else {
        await taskService.create(payload)
      }
      await Promise.all([refreshTasks(), refreshAnalytics(), refreshNotifications()])
      setIsModalOpen(false)
    } catch (err) {
      setFormError(err.message || 'Failed to save task to backend.')
    } finally {
      setIsSaving(false)
    }
  }

  const handleToggleComplete = async (taskId) => {
    const target = tasks.find((t) => t.id === taskId)
    if (!target) return
    setApiError(null)
    try {
      await taskService.update(taskId, {
        status: target.status === 'completed' ? 'pending' : 'completed',
      })
      await Promise.all([refreshTasks(), refreshAnalytics(), refreshNotifications()])
    } catch (err) {
      setApiError(err.message || 'Failed to update task status.')
    }
  }

  const confirmDelete = async () => {
    if (!taskToDelete) return
    setApiError(null)
    try {
      await taskService.remove(taskToDelete.id)
      await Promise.all([refreshTasks(), refreshAnalytics(), refreshNotifications()])
      setTaskToDelete(null)
    } catch (err) {
      setApiError(err.message || 'Failed to delete task.')
      setTaskToDelete(null)
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h2 className="text-lg font-semibold text-[#F5F5F7]">Tasks Management</h2>
          <p className="text-xs text-[#969EAD]">
            Organize priorities, deadlines, categories, and track progress.
          </p>
        </div>

        <button
          type="button"
          onClick={openCreateModal}
          className="inline-flex items-center gap-2 rounded-lg bg-[#8B7CFF] px-4 py-2 text-xs font-medium text-white transition hover:bg-[#7A69F5]"
        >
          <Plus className="h-4 w-4" />
          Add Task
        </button>
      </div>

      {apiError && (
        <ErrorState title="Task Operation Failed" message={apiError} onRetry={() => setApiError(null)} />
      )}

      <div className="grid grid-cols-1 gap-3 rounded-xl border border-[#252C3A] bg-[#151A24] p-4 sm:grid-cols-2 lg:grid-cols-6">
        <div className="relative lg:col-span-2">
          <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-[#969EAD]" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search tasks by title or description..."
            className="w-full rounded-lg border border-[#252C3A] bg-[#10131B] py-2 pl-9 pr-3 text-xs text-[#F5F5F7] placeholder:text-[#969EAD] focus:border-[#8B7CFF] focus:outline-none"
          />
        </div>

        <select
          aria-label="Filter by status"
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="rounded-lg border border-[#252C3A] bg-[#10131B] px-3 py-2 text-xs text-[#F5F5F7] focus:border-[#8B7CFF] focus:outline-none"
        >
          <option value="all">All Statuses</option>
          <option value="pending">Pending</option>
          <option value="in_progress">In Progress</option>
          <option value="completed">Completed</option>
          <option value="overdue">Overdue</option>
        </select>

        <select
          aria-label="Filter by priority"
          value={priorityFilter}
          onChange={(e) => setPriorityFilter(e.target.value)}
          className="rounded-lg border border-[#252C3A] bg-[#10131B] px-3 py-2 text-xs text-[#F5F5F7] focus:border-[#8B7CFF] focus:outline-none"
        >
          <option value="all">All Priorities</option>
          <option value="urgent">Urgent</option>
          <option value="high">High</option>
          <option value="medium">Medium</option>
          <option value="low">Low</option>
        </select>

        <select
          aria-label="Filter by category"
          value={categoryFilter}
          onChange={(e) => setCategoryFilter(e.target.value)}
          className="rounded-lg border border-[#252C3A] bg-[#10131B] px-3 py-2 text-xs text-[#F5F5F7] focus:border-[#8B7CFF] focus:outline-none"
        >
          {categories.map((cat) => (
            <option key={cat} value={cat}>
              {cat === 'all' ? 'All Categories' : cat}
            </option>
          ))}
        </select>

        <select
          aria-label="Sort tasks"
          value={sortBy}
          onChange={(e) => setSortBy(e.target.value)}
          className="rounded-lg border border-[#252C3A] bg-[#10131B] px-3 py-2 text-xs text-[#F5F5F7] focus:border-[#8B7CFF] focus:outline-none"
        >
          <option value="created_at">Sort: Newest</option>
          <option value="deadline">Sort: Deadline</option>
          <option value="priority">Sort: Priority</option>
        </select>
      </div>

      <div className="space-y-3">
        {filteredTasks.length === 0 ? (
          <EmptyState
            icon={CheckSquare}
            title="No matching tasks"
            description="Create a new task or adjust your search and filters."
            action={
              <button
                type="button"
                onClick={openCreateModal}
                className="rounded-lg bg-[#8B7CFF] px-3.5 py-2 text-xs font-medium text-white hover:bg-[#7A69F5]"
              >
                Create Task
              </button>
            }
          />
        ) : (
          filteredTasks.map((task) => (
            <TaskCard
              key={task.id}
              task={task}
              onToggleComplete={handleToggleComplete}
              onEdit={openEditModal}
              onDelete={(t) => setTaskToDelete(t)}
            />
          ))
        )}
      </div>

      <Modal
        isOpen={isModalOpen}
        onClose={() => setIsModalOpen(false)}
        title={editingTask ? 'Edit Task' : 'Create New Task'}
      >
        <form onSubmit={handleSave} className="space-y-4">
          {formError && (
            <p className="rounded-lg border border-rose-500/30 bg-rose-500/10 px-3 py-2 text-xs text-rose-300">
              {formError}
            </p>
          )}

          <div>
            <label className="mb-1.5 block text-xs font-medium text-[#969EAD]">Title *</label>
            <input
              type="text"
              value={form.title}
              onChange={(e) => setForm({ ...form, title: e.target.value })}
              placeholder="e.g., Finalize quarterly roadmap"
              className="w-full rounded-lg border border-[#252C3A] bg-[#10131B] px-3 py-2 text-sm text-[#F5F5F7] focus:border-[#8B7CFF] focus:outline-none"
            />
          </div>

          <div>
            <label className="mb-1.5 block text-xs font-medium text-[#969EAD]">Description</label>
            <textarea
              rows={3}
              value={form.description}
              onChange={(e) => setForm({ ...form, description: e.target.value })}
              placeholder="Optional notes..."
              className="w-full rounded-lg border border-[#252C3A] bg-[#10131B] px-3 py-2 text-sm text-[#F5F5F7] focus:border-[#8B7CFF] focus:outline-none"
            />
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label className="mb-1.5 block text-xs font-medium text-[#969EAD]">Priority</label>
              <select
                value={form.priority}
                onChange={(e) => setForm({ ...form, priority: e.target.value })}
                className="w-full rounded-lg border border-[#252C3A] bg-[#10131B] px-3 py-2 text-xs text-[#F5F5F7] focus:border-[#8B7CFF] focus:outline-none"
              >
                <option value="low">Low</option>
                <option value="medium">Medium</option>
                <option value="high">High</option>
                <option value="urgent">Urgent</option>
              </select>
            </div>

            <div>
              <label className="mb-1.5 block text-xs font-medium text-[#969EAD]">Status</label>
              <select
                value={form.status}
                onChange={(e) => setForm({ ...form, status: e.target.value })}
                className="w-full rounded-lg border border-[#252C3A] bg-[#10131B] px-3 py-2 text-xs text-[#F5F5F7] focus:border-[#8B7CFF] focus:outline-none"
              >
                <option value="pending">Pending</option>
                <option value="in_progress">In Progress</option>
                <option value="completed">Completed</option>
              </select>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <div>
              <label className="mb-1.5 block text-xs font-medium text-[#969EAD]">Due Date</label>
              <input
                type="date"
                value={form.dueDate}
                onChange={(e) => setForm({ ...form, dueDate: e.target.value })}
                className="w-full rounded-lg border border-[#252C3A] bg-[#10131B] px-3 py-2 text-xs text-[#F5F5F7] focus:border-[#8B7CFF] focus:outline-none"
              />
            </div>

            <div>
              <label className="mb-1.5 block text-xs font-medium text-[#969EAD]">Due Time</label>
              <input
                type="time"
                value={form.dueTime}
                onChange={(e) => setForm({ ...form, dueTime: e.target.value })}
                className="w-full rounded-lg border border-[#252C3A] bg-[#10131B] px-3 py-2 text-xs text-[#F5F5F7] focus:border-[#8B7CFF] focus:outline-none"
              />
            </div>

            <div>
              <label className="mb-1.5 block text-xs font-medium text-[#969EAD]">Category</label>
              <input
                type="text"
                value={form.category}
                onChange={(e) => setForm({ ...form, category: e.target.value })}
                className="w-full rounded-lg border border-[#252C3A] bg-[#10131B] px-3 py-2 text-xs text-[#F5F5F7] focus:border-[#8B7CFF] focus:outline-none"
              />
            </div>
          </div>

          <div className="flex justify-end gap-2.5 pt-2">
            <button
              type="button"
              onClick={() => setIsModalOpen(false)}
              className="rounded-lg border border-[#252C3A] bg-[#10131B] px-4 py-2 text-xs font-medium text-[#F5F5F7] hover:bg-[#252C3A]/60"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={isSaving}
              className="rounded-lg bg-[#8B7CFF] px-4 py-2 text-xs font-medium text-white hover:bg-[#7A69F5] disabled:opacity-50"
            >
              {isSaving ? 'Saving...' : editingTask ? 'Save Changes' : 'Create Task'}
            </button>
          </div>
        </form>
      </Modal>

      <ConfirmationDialog
        isOpen={Boolean(taskToDelete)}
        onClose={() => setTaskToDelete(null)}
        onConfirm={confirmDelete}
        title="Delete Task"
        message={`Are you sure you want to permanently delete "${taskToDelete?.title}"?`}
        confirmLabel="Delete"
      />
    </div>
  )
}
