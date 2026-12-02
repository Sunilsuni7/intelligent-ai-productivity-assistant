import { Calendar, CheckCircle2, Circle, Clock, Pencil, Trash2, AlertCircle } from 'lucide-react'
import { cn } from '../utils/cn'

const PRIORITY_STYLES = {
  urgent: 'border-fuchsia-500/40 bg-fuchsia-500/15 text-fuchsia-300',
  high: 'border-rose-500/30 bg-rose-500/10 text-rose-300',
  medium: 'border-amber-500/30 bg-amber-500/10 text-amber-300',
  low: 'border-[#6EA8FE]/30 bg-[#6EA8FE]/10 text-[#6EA8FE]',
}

export default function TaskCard({ task, onToggleComplete, onEdit, onDelete }) {
  const isCompleted = task.status === 'completed'
  const isInProgress = task.status === 'in_progress'
  const todayStr = new Date().toISOString().slice(0, 10)
  const isOverdue = !isCompleted && Boolean(task.dueDate) && task.dueDate < todayStr

  return (
    <div className="flex flex-col justify-between gap-4 rounded-xl border border-[#252C3A] bg-[#151A24] p-4 transition hover:border-[#343E52] sm:flex-row sm:items-center">
      <div className="flex items-start gap-3.5">
        <button
          type="button"
          onClick={() => onToggleComplete(task.id)}
          aria-label={isCompleted ? `Reopen "${task.title}"` : `Mark "${task.title}" completed`}
          className="mt-0.5 text-[#969EAD] transition hover:text-[#8B7CFF]"
        >
          {isCompleted ? (
            <CheckCircle2 className="h-5 w-5 text-emerald-400" />
          ) : (
            <Circle className="h-5 w-5" />
          )}
        </button>

        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h3
              className={cn(
                'text-sm font-medium',
                isCompleted ? 'text-[#969EAD] line-through' : 'text-[#F5F5F7]'
              )}
            >
              {task.title}
            </h3>
            <span
              className={cn(
                'rounded-md border px-2 py-0.5 text-[11px] font-medium capitalize',
                PRIORITY_STYLES[task.priority] || PRIORITY_STYLES.medium
              )}
            >
              {task.priority}
            </span>
            {isInProgress && (
              <span className="rounded-md border border-[#8B7CFF]/30 bg-[#8B7CFF]/10 px-2 py-0.5 text-[11px] font-medium text-[#8B7CFF]">
                In Progress
              </span>
            )}
            {isOverdue && (
              <span className="inline-flex items-center gap-1 rounded-md border border-rose-500/40 bg-rose-500/15 px-2 py-0.5 text-[11px] font-medium text-rose-300">
                <AlertCircle className="h-3 w-3" />
                Overdue
              </span>
            )}
            {task.category && (
              <span className="rounded-md border border-[#252C3A] bg-[#10131B] px-2 py-0.5 text-[11px] text-[#969EAD]">
                {task.category}
              </span>
            )}
          </div>
          {task.description && (
            <p className="mt-1 text-xs text-[#969EAD]">{task.description}</p>
          )}
          {task.dueDate && (
            <div className="mt-2 flex flex-wrap items-center gap-3 font-mono text-[11px] text-[#969EAD]">
              <span className="inline-flex items-center gap-1.5">
                <Calendar className="h-3 w-3" />
                <span>Due {task.dueDate}</span>
              </span>
              {task.dueTime && (
                <span className="inline-flex items-center gap-1">
                  <Clock className="h-3 w-3" />
                  <span>{task.dueTime}</span>
                </span>
              )}
            </div>
          )}
        </div>
      </div>

      <div className="flex items-center gap-1.5 self-end sm:self-center">
        <button
          type="button"
          onClick={() => onEdit(task)}
          aria-label={`Edit ${task.title}`}
          className="rounded-lg border border-[#252C3A] bg-[#10131B] p-2 text-[#969EAD] transition hover:border-[#6EA8FE] hover:text-[#F5F5F7]"
        >
          <Pencil className="h-3.5 w-3.5" />
        </button>
        <button
          type="button"
          onClick={() => onDelete(task)}
          aria-label={`Delete ${task.title}`}
          className="rounded-lg border border-[#252C3A] bg-[#10131B] p-2 text-[#969EAD] transition hover:border-rose-500/50 hover:text-rose-400"
        >
          <Trash2 className="h-3.5 w-3.5" />
        </button>
      </div>
    </div>
  )
}
