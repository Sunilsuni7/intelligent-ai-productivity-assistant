import { Bell, Calendar, CheckCircle2, Clock, Pencil, Repeat, Trash2, XCircle } from 'lucide-react'
import { cn } from '../utils/cn'

export default function ReminderCard({ reminder, onToggleComplete, onDismiss, onEdit, onDelete }) {
  const isCompleted = reminder.status === 'completed'
  const isDismissed = reminder.status === 'dismissed'
  const isClosed = isCompleted || isDismissed
  const todayStr = new Date().toISOString().slice(0, 10)
  const isOverdue = !isClosed && reminder.date < todayStr

  return (
    <div className="flex flex-col justify-between gap-4 rounded-xl border border-[#252C3A] bg-[#151A24] p-4 transition hover:border-[#343E52] sm:flex-row sm:items-center">
      <div className="flex items-start gap-3.5">
        <div
          className={cn(
            'mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border',
            isCompleted
              ? 'border-emerald-500/30 bg-emerald-500/10 text-emerald-400'
              : isDismissed
              ? 'border-[#252C3A] bg-[#10131B] text-[#969EAD]'
              : isOverdue
              ? 'border-rose-500/30 bg-rose-500/10 text-rose-400'
              : 'border-[#8B7CFF]/30 bg-[#8B7CFF]/10 text-[#8B7CFF]'
          )}
        >
          {isCompleted ? <CheckCircle2 className="h-4 w-4" /> : <Bell className="h-4 w-4" />}
        </div>

        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h3
              className={cn(
                'text-sm font-medium',
                isClosed ? 'text-[#969EAD] line-through' : 'text-[#F5F5F7]'
              )}
            >
              {reminder.title}
            </h3>
            {reminder.recurrence && reminder.recurrence !== 'none' && (
              <span className="inline-flex items-center gap-1 rounded border border-[#8B7CFF]/30 bg-[#8B7CFF]/10 px-2 py-0.5 text-[10px] font-medium capitalize text-[#8B7CFF]">
                <Repeat className="h-2.5 w-2.5" />
                {reminder.recurrence === 'custom'
                  ? `Every ${reminder.recurrenceIntervalDays || 1}d`
                  : reminder.recurrence}
              </span>
            )}
            {isOverdue && (
              <span className="rounded border border-rose-500/30 bg-rose-500/10 px-2 py-0.5 text-[10px] font-medium text-rose-300">
                Overdue
              </span>
            )}
          </div>

          <div className="mt-1.5 flex flex-wrap items-center gap-3 font-mono text-xs text-[#969EAD]">
            <span className="inline-flex items-center gap-1">
              <Calendar className="h-3 w-3" />
              {reminder.date}
            </span>
            <span className="inline-flex items-center gap-1">
              <Clock className="h-3 w-3" />
              {reminder.time}
            </span>
            <span
              className={cn(
                'rounded px-1.5 py-0.5 text-[10px] uppercase',
                isCompleted
                  ? 'bg-emerald-500/10 text-emerald-400'
                  : isDismissed
                  ? 'bg-[#252C3A] text-[#969EAD]'
                  : 'bg-[#6EA8FE]/10 text-[#6EA8FE]'
              )}
            >
              {reminder.status}
            </span>
          </div>
        </div>
      </div>

      <div className="flex items-center gap-1.5 self-end sm:self-center">
        <button
          type="button"
          onClick={() => onToggleComplete(reminder.id)}
          className="rounded-lg border border-[#252C3A] bg-[#10131B] px-2.5 py-1.5 text-xs font-medium text-[#969EAD] transition hover:border-[#8B7CFF] hover:text-[#F5F5F7]"
        >
          {isCompleted ? 'Reopen' : 'Done'}
        </button>
        {!isClosed && onDismiss && (
          <button
            type="button"
            onClick={() => onDismiss(reminder.id)}
            title="Dismiss reminder"
            aria-label={`Dismiss ${reminder.title}`}
            className="rounded-lg border border-[#252C3A] bg-[#10131B] p-2 text-[#969EAD] transition hover:border-amber-500/50 hover:text-amber-300"
          >
            <XCircle className="h-3.5 w-3.5" />
          </button>
        )}
        <button
          type="button"
          onClick={() => onEdit(reminder)}
          aria-label={`Edit ${reminder.title}`}
          className="rounded-lg border border-[#252C3A] bg-[#10131B] p-2 text-[#969EAD] transition hover:border-[#6EA8FE] hover:text-[#F5F5F7]"
        >
          <Pencil className="h-3.5 w-3.5" />
        </button>
        <button
          type="button"
          onClick={() => onDelete(reminder)}
          aria-label={`Delete ${reminder.title}`}
          className="rounded-lg border border-[#252C3A] bg-[#10131B] p-2 text-[#969EAD] transition hover:border-rose-500/50 hover:text-rose-400"
        >
          <Trash2 className="h-3.5 w-3.5" />
        </button>
      </div>
    </div>
  )
}
