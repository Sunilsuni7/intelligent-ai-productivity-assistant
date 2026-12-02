import { Bot, User, Wrench, CheckCircle2, AlertCircle, ShieldAlert, Volume2, Square } from 'lucide-react'
import { cn } from '../utils/cn'

export default function ChatMessage({
  message,
  ttsSupported = false,
  isSpeaking = false,
  onPlaySpeech,
  onStopSpeech,
}) {
  const isUser = message.role === 'user'
  const formattedTime = message.timestamp
    ? new Date(message.timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
    : ''

  const statusBadge = () => {
    if (!message.tool || message.tool === 'none') return null
    const status = message.status || 'SUCCESS'
    const isPending = status === 'PENDING_CONFIRMATION'
    const isError = status === 'ERROR'

    return (
      <div
        className={cn(
          'mt-2.5 inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1 font-mono text-[11px]',
          isPending
            ? 'border-amber-500/30 bg-amber-500/10 text-amber-300'
            : isError
            ? 'border-rose-500/30 bg-rose-500/10 text-rose-300'
            : 'border-[#6EA8FE]/30 bg-[#6EA8FE]/10 text-[#6EA8FE]'
        )}
      >
        {isPending ? (
          <ShieldAlert className="h-3 w-3" />
        ) : isError ? (
          <AlertCircle className="h-3 w-3" />
        ) : (
          <CheckCircle2 className="h-3 w-3" />
        )}
        <Wrench className="h-3 w-3" />
        <span>{message.tool}</span>
        <span className="opacity-70">• {status}</span>
        {message.duration && <span className="opacity-70">({message.duration})</span>}
      </div>
    )
  }

  return (
    <div className={cn('flex gap-3', isUser ? 'flex-row-reverse' : 'flex-row')}>
      <div
        className={cn(
          'flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border',
          isUser
            ? 'border-[#252C3A] bg-[#151A24] text-[#969EAD]'
            : 'border-[#8B7CFF]/30 bg-[#8B7CFF]/15 text-[#8B7CFF]'
        )}
      >
        {isUser ? <User className="h-4 w-4" /> : <Bot className="h-4 w-4" />}
      </div>

      <div className={cn('max-w-[82%] space-y-1', isUser ? 'items-end text-right' : 'items-start')}>
        <div
          className={cn(
            'rounded-xl border px-4 py-3 text-sm leading-relaxed whitespace-pre-wrap',
            isUser
              ? 'border-[#8B7CFF]/30 bg-[#8B7CFF]/12 text-[#F5F5F7]'
              : 'border-[#252C3A] bg-[#151A24] text-[#F5F5F7]'
          )}
        >
          <p>{message.content}</p>
          {!isUser && message.data?.task_id && (
            <div className="mt-2 rounded-lg border border-emerald-500/25 bg-emerald-500/10 px-3 py-1.5 text-xs text-emerald-300">
              Task #{message.data.task_id}: {message.data.title}
              {message.data.due_date ? ` • Due ${message.data.due_date}` : ''}
            </div>
          )}
          {!isUser && message.data?.reminder_id && (
            <div className="mt-2 rounded-lg border border-[#6EA8FE]/25 bg-[#6EA8FE]/10 px-3 py-1.5 text-xs text-[#6EA8FE]">
              Reminder #{message.data.reminder_id}: {message.data.title} ({message.data.reminder_date} at {message.data.reminder_time})
            </div>
          )}
          {!isUser && statusBadge()}
        </div>
        <div className="flex items-center gap-2 px-1">
          {formattedTime && (
            <span className="font-mono text-[11px] text-[#969EAD]">{formattedTime}</span>
          )}
          {!isUser && ttsSupported && message.content && (
            <button
              type="button"
              onClick={() => (isSpeaking ? onStopSpeech?.() : onPlaySpeech?.(message.content, message.id))}
              aria-label={isSpeaking ? 'Stop speaking' : 'Play response'}
              className="inline-flex items-center gap-1 rounded px-1.5 py-0.5 text-[11px] text-[#969EAD] transition hover:bg-[#151A24] hover:text-[#F5F5F7]"
            >
              {isSpeaking ? (
                <>
                  <Square className="h-3 w-3 text-rose-400" />
                  <span>Stop</span>
                </>
              ) : (
                <>
                  <Volume2 className="h-3 w-3 text-[#8B7CFF]" />
                  <span>Play</span>
                </>
              )}
            </button>
          )}
        </div>
      </div>
    </div>
  )
}
