import { useState, useEffect, useCallback, useMemo } from 'react'
import { Bell, Calendar as CalendarIcon, ChevronLeft, ChevronRight, Plus } from 'lucide-react'
import ReminderCard from '../components/ReminderCard'
import Modal from '../components/Modal'
import ConfirmationDialog from '../components/ConfirmationDialog'
import EmptyState from '../components/EmptyState'
import ErrorState from '../components/ErrorState'
import { reminderService } from '../services/reminderService'
import { taskService } from '../services/taskService'
import { calendarService } from '../services/calendarService'
import { useApp } from '../context/AppContext'

const EMPTY_REMINDER = {
  title: '',
  date: new Date().toISOString().slice(0, 10),
  time: '09:00',
  recurrence: 'none',
  recurrenceIntervalDays: 7,
}

const WEEKDAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']

function toIsoDate(d) {
  const y = d.getFullYear()
  const m = String(d.getMonth() + 1).padStart(2, '0')
  const day = String(d.getDate()).padStart(2, '0')
  return `${y}-${m}-${day}`
}

export default function Reminders() {
  const {
    reminders,
    refreshReminders,
    refreshTasks,
    refreshAnalytics,
    refreshNotifications,
    activeConversationId,
  } = useApp()

  const [form, setForm] = useState(EMPTY_REMINDER)
  const [formError, setFormError] = useState('')
  const [apiError, setApiError] = useState(null)
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [editingReminder, setEditingReminder] = useState(null)
  const [editingTaskItem, setEditingTaskItem] = useState(null)
  const [reminderToDelete, setReminderToDelete] = useState(null)

  // Calendar state
  const [calendarMode, setCalendarMode] = useState('month') // 'month' | 'week'
  const [cursorDate, setCursorDate] = useState(() => new Date())
  const [calendarItems, setCalendarItems] = useState([])

  const todayStr = new Date().toISOString().slice(0, 10)
  const overdueReminders = reminders.filter((r) => r.status === 'pending' && r.date < todayStr)
  const upcomingReminders = reminders.filter((r) => r.status === 'pending' && r.date >= todayStr)
  const closedReminders = reminders.filter((r) => r.status === 'completed' || r.status === 'dismissed')

  const { rangeStart, rangeEnd, gridDays, headerLabel } = useMemo(() => {
    if (calendarMode === 'week') {
      const d = new Date(cursorDate)
      const dayOfWeek = (d.getDay() + 6) % 7 // Monday = 0
      const monday = new Date(d)
      monday.setDate(d.getDate() - dayOfWeek)
      const days = Array.from({ length: 7 }, (_, i) => {
        const dt = new Date(monday)
        dt.setDate(monday.getDate() + i)
        return { date: dt, iso: toIsoDate(dt), inMonth: true }
      })
      const startIso = days[0].iso
      const endIso = days[6].iso
      return {
        rangeStart: startIso,
        rangeEnd: endIso,
        gridDays: days,
        headerLabel: `Week of ${startIso}`,
      }
    }

    const year = cursorDate.getFullYear()
    const month = cursorDate.getMonth()
    const firstOfMonth = new Date(year, month, 1)
    const lastOfMonth = new Date(year, month + 1, 0)
    const startPad = (firstOfMonth.getDay() + 6) % 7
    const totalDays = lastOfMonth.getDate()
    const cells = []

    for (let i = startPad - 1; i >= 0; i--) {
      const dt = new Date(year, month, -i)
      cells.push({ date: dt, iso: toIsoDate(dt), inMonth: false })
    }
    for (let day = 1; day <= totalDays; day++) {
      const dt = new Date(year, month, day)
      cells.push({ date: dt, iso: toIsoDate(dt), inMonth: true })
    }
    while (cells.length % 7 !== 0) {
      const last = cells[cells.length - 1].date
      const dt = new Date(last)
      dt.setDate(last.getDate() + 1)
      cells.push({ date: dt, iso: toIsoDate(dt), inMonth: false })
    }

    return {
      rangeStart: cells[0].iso,
      rangeEnd: cells[cells.length - 1].iso,
      gridDays: cells,
      headerLabel: firstOfMonth.toLocaleDateString(undefined, { month: 'long', year: 'numeric' }),
    }
  }, [calendarMode, cursorDate])

  const loadCalendar = useCallback(async () => {
    try {
      const res = await calendarService.getItems({ startDate: rangeStart, endDate: rangeEnd })
      setCalendarItems(res?.items || [])
    } catch {
      // Keep previous items if calendar fetch fails
    }
  }, [rangeStart, rangeEnd])

  useEffect(() => {
    loadCalendar()
  }, [loadCalendar, reminders])

  const itemsByDate = useMemo(() => {
    const map = {}
    calendarItems.forEach((item) => {
      if (!map[item.date]) map[item.date] = []
      map[item.date].push(item)
    })
    return map
  }, [calendarItems])

  const shiftPeriod = (dir) => {
    setCursorDate((prev) => {
      const d = new Date(prev)
      if (calendarMode === 'week') {
        d.setDate(d.getDate() + dir * 7)
      } else {
        d.setMonth(d.getMonth() + dir)
      }
      return d
    })
  }

  const refreshAllSynced = async () => {
    await Promise.all([
      refreshReminders(),
      refreshTasks(),
      refreshAnalytics(),
      refreshNotifications(),
      loadCalendar(),
    ])
  }

  const handleCreate = async (e) => {
    e.preventDefault()
    if (!form.title.trim() || !form.date || !form.time) {
      setFormError('Title, date, and time are all required.')
      return
    }
    setFormError('')
    setApiError(null)
    setIsSubmitting(true)
    try {
      await reminderService.create({
        title: form.title.trim(),
        reminder_date: form.date,
        reminder_time: form.time,
        recurrence: form.recurrence,
        recurrence_interval_days:
          form.recurrence === 'custom' ? Number(form.recurrenceIntervalDays || 1) : null,
        session_id: activeConversationId,
      })
      await refreshAllSynced()
      setForm(EMPTY_REMINDER)
    } catch (err) {
      setFormError(err.message || 'Failed to create reminder.')
    } finally {
      setIsSubmitting(false)
    }
  }

  const handleSaveEdit = async (e) => {
    e.preventDefault()
    if (!editingReminder?.title.trim() || !editingReminder?.date || !editingReminder?.time) {
      return
    }
    setApiError(null)
    try {
      await reminderService.update(editingReminder.id, {
        title: editingReminder.title.trim(),
        reminder_date: editingReminder.date,
        reminder_time: editingReminder.time,
        recurrence: editingReminder.recurrence || 'none',
        recurrence_interval_days:
          editingReminder.recurrence === 'custom'
            ? Number(editingReminder.recurrenceIntervalDays || 1)
            : null,
      })
      await refreshAllSynced()
      setEditingReminder(null)
    } catch (err) {
      setApiError(err.message || 'Failed to update reminder.')
    }
  }

  const handleSaveTaskEdit = async (e) => {
    e.preventDefault()
    if (!editingTaskItem?.title.trim()) return
    setApiError(null)
    try {
      await taskService.update(editingTaskItem.id, {
        title: editingTaskItem.title.trim(),
        priority: editingTaskItem.priority,
        status: editingTaskItem.status,
        due_date: editingTaskItem.date || null,
      })
      await refreshAllSynced()
      setEditingTaskItem(null)
    } catch (err) {
      setApiError(err.message || 'Failed to update scheduled task.')
    }
  }

  const handleToggle = async (id) => {
    const target = reminders.find((r) => r.id === id)
    if (!target) return
    setApiError(null)
    try {
      await reminderService.update(id, {
        status: target.status === 'completed' ? 'pending' : 'completed',
      })
      await refreshAllSynced()
    } catch (err) {
      setApiError(err.message || 'Failed to update reminder.')
    }
  }

  const handleDismiss = async (id) => {
    setApiError(null)
    try {
      await reminderService.update(id, { status: 'dismissed' })
      await refreshAllSynced()
    } catch (err) {
      setApiError(err.message || 'Failed to dismiss reminder.')
    }
  }

  const handleDelete = async () => {
    if (!reminderToDelete) return
    setApiError(null)
    try {
      await reminderService.remove(reminderToDelete.id)
      await refreshAllSynced()
      setReminderToDelete(null)
    } catch (err) {
      setApiError(err.message || 'Failed to delete reminder.')
      setReminderToDelete(null)
    }
  }

  const openCalendarItem = (item) => {
    if (item.item_type === 'reminder') {
      setEditingReminder({
        id: item.id,
        title: item.title,
        date: item.date,
        time: item.time,
        recurrence: item.recurrence || 'none',
        recurrenceIntervalDays: item.recurrence_interval_days || 7,
      })
    } else {
      setEditingTaskItem({ ...item })
    }
  }

  const itemBadgeStyle = (vStatus) => {
    if (vStatus === 'overdue') return 'border-rose-500/40 bg-rose-500/15 text-rose-300'
    if (vStatus === 'completed') return 'border-emerald-500/30 bg-emerald-500/10 text-emerald-300 line-through'
    if (vStatus === 'dismissed') return 'border-[#252C3A] bg-[#10131B] text-[#969EAD]'
    return 'border-[#6EA8FE]/30 bg-[#6EA8FE]/10 text-[#6EA8FE]'
  }

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-lg font-semibold text-[#F5F5F7]">Calendar & Reminders</h2>
        <p className="text-xs text-[#969EAD]">
          Schedule one-time or recurring reminders and view tasks &amp; deadlines on your calendar.
        </p>
      </div>

      {apiError && (
        <ErrorState
          title="Reminder Operation Failed"
          message={apiError}
          onRetry={() => setApiError(null)}
        />
      )}

      {/* Create Reminder Form */}
      <form onSubmit={handleCreate} className="rounded-xl border border-[#252C3A] bg-[#151A24] p-5">
        <h3 className="text-sm font-semibold text-[#F5F5F7]">Create Reminder</h3>
        {formError && (
          <p className="mt-2 rounded-lg border border-rose-500/30 bg-rose-500/10 px-3 py-2 text-xs text-rose-300">
            {formError}
          </p>
        )}

        <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-6">
          <input
            type="text"
            value={form.title}
            onChange={(e) => setForm({ ...form, title: e.target.value })}
            placeholder="Reminder title..."
            className="rounded-lg border border-[#252C3A] bg-[#10131B] px-3 py-2 text-xs text-[#F5F5F7] placeholder:text-[#969EAD] focus:border-[#8B7CFF] focus:outline-none lg:col-span-2"
          />
          <input
            type="date"
            aria-label="Reminder date"
            value={form.date}
            onChange={(e) => setForm({ ...form, date: e.target.value })}
            className="rounded-lg border border-[#252C3A] bg-[#10131B] px-3 py-2 text-xs text-[#F5F5F7] focus:border-[#8B7CFF] focus:outline-none"
          />
          <input
            type="time"
            aria-label="Reminder time"
            value={form.time}
            onChange={(e) => setForm({ ...form, time: e.target.value })}
            className="rounded-lg border border-[#252C3A] bg-[#10131B] px-3 py-2 text-xs text-[#F5F5F7] focus:border-[#8B7CFF] focus:outline-none"
          />
          <select
            aria-label="Reminder recurrence"
            value={form.recurrence}
            onChange={(e) => setForm({ ...form, recurrence: e.target.value })}
            className="rounded-lg border border-[#252C3A] bg-[#10131B] px-3 py-2 text-xs text-[#F5F5F7] focus:border-[#8B7CFF] focus:outline-none"
          >
            <option value="none">One-time</option>
            <option value="daily">Daily</option>
            <option value="weekly">Weekly</option>
            <option value="monthly">Monthly</option>
            <option value="custom">Custom Interval</option>
          </select>

          <div className="flex gap-2">
            {form.recurrence === 'custom' && (
              <input
                type="number"
                min={1}
                max={365}
                aria-label="Custom interval days"
                value={form.recurrenceIntervalDays}
                onChange={(e) => setForm({ ...form, recurrenceIntervalDays: e.target.value })}
                className="w-16 rounded-lg border border-[#252C3A] bg-[#10131B] px-2 py-2 text-xs text-[#F5F5F7]"
                title="Repeat every N days"
              />
            )}
            <button
              type="submit"
              disabled={isSubmitting}
              className="inline-flex w-full items-center justify-center gap-1.5 rounded-lg bg-[#8B7CFF] px-4 py-2 text-xs font-medium text-white transition hover:bg-[#7A69F5] disabled:opacity-50"
            >
              <Plus className="h-3.5 w-3.5" />
              Add
            </button>
          </div>
        </div>
      </form>

      {/* Calendar & Schedule View */}
      <div className="rounded-xl border border-[#252C3A] bg-[#151A24] p-5">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <CalendarIcon className="h-4 w-4 text-[#8B7CFF]" />
            <h3 className="text-sm font-semibold text-[#F5F5F7]">{headerLabel}</h3>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <div className="inline-flex rounded-lg border border-[#252C3A] bg-[#10131B] p-0.5 text-xs">
              <button
                type="button"
                onClick={() => setCalendarMode('month')}
                className={`rounded-md px-3 py-1 transition ${
                  calendarMode === 'month' ? 'bg-[#8B7CFF] text-white' : 'text-[#969EAD]'
                }`}
              >
                Month
              </button>
              <button
                type="button"
                onClick={() => setCalendarMode('week')}
                className={`rounded-md px-3 py-1 transition ${
                  calendarMode === 'week' ? 'bg-[#8B7CFF] text-white' : 'text-[#969EAD]'
                }`}
              >
                Week
              </button>
            </div>

            <div className="inline-flex items-center gap-1">
              <button
                type="button"
                onClick={() => shiftPeriod(-1)}
                aria-label="Previous period"
                className="rounded-lg border border-[#252C3A] bg-[#10131B] p-1.5 text-[#969EAD] hover:text-[#F5F5F7]"
              >
                <ChevronLeft className="h-4 w-4" />
              </button>
              <button
                type="button"
                onClick={() => setCursorDate(new Date())}
                className="rounded-lg border border-[#252C3A] bg-[#10131B] px-2.5 py-1 text-xs text-[#969EAD] hover:text-[#F5F5F7]"
              >
                Today
              </button>
              <button
                type="button"
                onClick={() => shiftPeriod(1)}
                aria-label="Next period"
                className="rounded-lg border border-[#252C3A] bg-[#10131B] p-1.5 text-[#969EAD] hover:text-[#F5F5F7]"
              >
                <ChevronRight className="h-4 w-4" />
              </button>
            </div>
          </div>
        </div>

        <div className="grid grid-cols-7 gap-1.5 text-center text-[11px] font-medium text-[#969EAD]">
          {WEEKDAYS.map((w) => (
            <div key={w} className="py-1">
              {w}
            </div>
          ))}
        </div>

        <div className="mt-1 grid grid-cols-7 gap-1.5">
          {gridDays.map((cell) => {
            const dayItems = itemsByDate[cell.iso] || []
            const isToday = cell.iso === todayStr
            return (
              <div
                key={cell.iso}
                className={`min-h-[84px] rounded-lg border p-1.5 text-left transition ${
                  isToday
                    ? 'border-[#8B7CFF]/60 bg-[#8B7CFF]/5'
                    : cell.inMonth
                    ? 'border-[#252C3A] bg-[#10131B]'
                    : 'border-[#252C3A]/50 bg-[#090B10] opacity-50'
                }`}
              >
                <p className={`font-mono text-[11px] ${isToday ? 'font-semibold text-[#8B7CFF]' : 'text-[#969EAD]'}`}>
                  {cell.date.getDate()}
                </p>
                <div className="mt-1 space-y-1">
                  {dayItems.slice(0, 3).map((item) => (
                    <button
                      key={`${item.item_type}-${item.id}`}
                      type="button"
                      onClick={() => openCalendarItem(item)}
                      className={`block w-full truncate rounded border px-1.5 py-0.5 text-left text-[10px] ${itemBadgeStyle(item.visual_status)}`}
                      title={`${item.title}${item.time ? ` (${item.time})` : ''}`}
                    >
                      {item.time ? `${item.time} ` : ''}
                      {item.title}
                    </button>
                  ))}
                  {dayItems.length > 3 && (
                    <p className="text-[10px] text-[#969EAD]">+{dayItems.length - 3} more</p>
                  )}
                </div>
              </div>
            )
          })}
        </div>
      </div>

      {/* Overdue Reminders */}
      {overdueReminders.length > 0 && (
        <div className="space-y-3">
          <h3 className="text-sm font-semibold text-rose-300">
            Overdue Reminders ({overdueReminders.length})
          </h3>
          {overdueReminders.map((rem) => (
            <ReminderCard
              key={rem.id}
              reminder={rem}
              onToggleComplete={handleToggle}
              onDismiss={handleDismiss}
              onEdit={(r) => setEditingReminder({ ...r })}
              onDelete={(r) => setReminderToDelete(r)}
            />
          ))}
        </div>
      )}

      {/* Upcoming Reminders */}
      <div className="space-y-3">
        <h3 className="text-sm font-semibold text-[#F5F5F7]">
          Upcoming Reminders ({upcomingReminders.length})
        </h3>
        {upcomingReminders.length === 0 ? (
          <EmptyState
            icon={Bell}
            title="No upcoming reminders"
            description="Create a reminder above to stay on schedule."
          />
        ) : (
          upcomingReminders.map((rem) => (
            <ReminderCard
              key={rem.id}
              reminder={rem}
              onToggleComplete={handleToggle}
              onDismiss={handleDismiss}
              onEdit={(r) => setEditingReminder({ ...r })}
              onDelete={(r) => setReminderToDelete(r)}
            />
          ))
        )}
      </div>

      {closedReminders.length > 0 && (
        <div className="space-y-3">
          <h3 className="text-sm font-semibold text-[#969EAD]">
            Completed &amp; Dismissed ({closedReminders.length})
          </h3>
          {closedReminders.map((rem) => (
            <ReminderCard
              key={rem.id}
              reminder={rem}
              onToggleComplete={handleToggle}
              onEdit={(r) => setEditingReminder({ ...r })}
              onDelete={(r) => setReminderToDelete(r)}
            />
          ))}
        </div>
      )}

      {/* Edit Reminder Modal */}
      <Modal
        isOpen={Boolean(editingReminder)}
        onClose={() => setEditingReminder(null)}
        title="Edit Reminder"
      >
        {editingReminder && (
          <form onSubmit={handleSaveEdit} className="space-y-4">
            <div>
              <label className="mb-1.5 block text-xs font-medium text-[#969EAD]">Title</label>
              <input
                type="text"
                value={editingReminder.title}
                onChange={(e) =>
                  setEditingReminder({ ...editingReminder, title: e.target.value })
                }
                className="w-full rounded-lg border border-[#252C3A] bg-[#10131B] px-3 py-2 text-sm text-[#F5F5F7] focus:border-[#8B7CFF] focus:outline-none"
              />
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="mb-1.5 block text-xs font-medium text-[#969EAD]">Date</label>
                <input
                  type="date"
                  value={editingReminder.date}
                  onChange={(e) =>
                    setEditingReminder({ ...editingReminder, date: e.target.value })
                  }
                  className="w-full rounded-lg border border-[#252C3A] bg-[#10131B] px-3 py-2 text-xs text-[#F5F5F7] focus:border-[#8B7CFF] focus:outline-none"
                />
              </div>
              <div>
                <label className="mb-1.5 block text-xs font-medium text-[#969EAD]">Time</label>
                <input
                  type="time"
                  value={editingReminder.time}
                  onChange={(e) =>
                    setEditingReminder({ ...editingReminder, time: e.target.value })
                  }
                  className="w-full rounded-lg border border-[#252C3A] bg-[#10131B] px-3 py-2 text-xs text-[#F5F5F7] focus:border-[#8B7CFF] focus:outline-none"
                />
              </div>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="mb-1.5 block text-xs font-medium text-[#969EAD]">Recurrence</label>
                <select
                  value={editingReminder.recurrence || 'none'}
                  onChange={(e) =>
                    setEditingReminder({ ...editingReminder, recurrence: e.target.value })
                  }
                  className="w-full rounded-lg border border-[#252C3A] bg-[#10131B] px-3 py-2 text-xs text-[#F5F5F7] focus:border-[#8B7CFF] focus:outline-none"
                >
                  <option value="none">One-time</option>
                  <option value="daily">Daily</option>
                  <option value="weekly">Weekly</option>
                  <option value="monthly">Monthly</option>
                  <option value="custom">Custom</option>
                </select>
              </div>
              {editingReminder.recurrence === 'custom' && (
                <div>
                  <label className="mb-1.5 block text-xs font-medium text-[#969EAD]">Every N days</label>
                  <input
                    type="number"
                    min={1}
                    max={365}
                    value={editingReminder.recurrenceIntervalDays || 1}
                    onChange={(e) =>
                      setEditingReminder({
                        ...editingReminder,
                        recurrenceIntervalDays: e.target.value,
                      })
                    }
                    className="w-full rounded-lg border border-[#252C3A] bg-[#10131B] px-3 py-2 text-xs text-[#F5F5F7]"
                  />
                </div>
              )}
            </div>

            <div className="flex justify-end gap-2.5 pt-2">
              <button
                type="button"
                onClick={() => setEditingReminder(null)}
                className="rounded-lg border border-[#252C3A] bg-[#10131B] px-4 py-2 text-xs font-medium text-[#F5F5F7]"
              >
                Cancel
              </button>
              <button
                type="submit"
                className="rounded-lg bg-[#8B7CFF] px-4 py-2 text-xs font-medium text-white hover:bg-[#7A69F5]"
              >
                Save Changes
              </button>
            </div>
          </form>
        )}
      </Modal>

      {/* Edit Task from Calendar Modal */}
      <Modal
        isOpen={Boolean(editingTaskItem)}
        onClose={() => setEditingTaskItem(null)}
        title="Edit Scheduled Task"
      >
        {editingTaskItem && (
          <form onSubmit={handleSaveTaskEdit} className="space-y-4">
            <div>
              <label className="mb-1.5 block text-xs font-medium text-[#969EAD]">Title</label>
              <input
                type="text"
                value={editingTaskItem.title}
                onChange={(e) =>
                  setEditingTaskItem({ ...editingTaskItem, title: e.target.value })
                }
                className="w-full rounded-lg border border-[#252C3A] bg-[#10131B] px-3 py-2 text-sm text-[#F5F5F7]"
              />
            </div>
            <div className="grid grid-cols-3 gap-3">
              <select
                value={editingTaskItem.priority}
                onChange={(e) =>
                  setEditingTaskItem({ ...editingTaskItem, priority: e.target.value })
                }
                className="rounded-lg border border-[#252C3A] bg-[#10131B] px-3 py-2 text-xs text-[#F5F5F7]"
              >
                <option value="low">Low</option>
                <option value="medium">Medium</option>
                <option value="high">High</option>
                <option value="urgent">Urgent</option>
              </select>
              <select
                value={editingTaskItem.status}
                onChange={(e) =>
                  setEditingTaskItem({ ...editingTaskItem, status: e.target.value })
                }
                className="rounded-lg border border-[#252C3A] bg-[#10131B] px-3 py-2 text-xs text-[#F5F5F7]"
              >
                <option value="pending">Pending</option>
                <option value="in_progress">In Progress</option>
                <option value="completed">Completed</option>
              </select>
              <input
                type="date"
                value={editingTaskItem.date}
                onChange={(e) =>
                  setEditingTaskItem({ ...editingTaskItem, date: e.target.value })
                }
                className="rounded-lg border border-[#252C3A] bg-[#10131B] px-3 py-2 text-xs text-[#F5F5F7]"
              />
            </div>
            <div className="flex justify-end gap-2.5 pt-2">
              <button
                type="button"
                onClick={() => setEditingTaskItem(null)}
                className="rounded-lg border border-[#252C3A] bg-[#10131B] px-4 py-2 text-xs font-medium text-[#F5F5F7]"
              >
                Cancel
              </button>
              <button
                type="submit"
                className="rounded-lg bg-[#8B7CFF] px-4 py-2 text-xs font-medium text-white hover:bg-[#7A69F5]"
              >
                Save Task
              </button>
            </div>
          </form>
        )}
      </Modal>

      <ConfirmationDialog
        isOpen={Boolean(reminderToDelete)}
        onClose={() => setReminderToDelete(null)}
        onConfirm={handleDelete}
        title="Delete Reminder"
        message={`Delete reminder "${reminderToDelete?.title}"?`}
        confirmLabel="Delete"
      />
    </div>
  )
}
