import { useState } from 'react'
import { Mic, MicOff, Send } from 'lucide-react'
import { cn } from '../utils/cn'

export default function ChatInput({
  onSend,
  onVoiceInput,
  isListening = false,
  isSending = false,
  voiceSupported = false,
  recognizedText = '',
  placeholder = 'Ask your assistant to manage tasks, check system info, or run a tool...',
}) {
  const [text, setText] = useState('')

  const handleSubmit = (e) => {
    e.preventDefault()
    const trimmed = text.trim()
    if (!trimmed || isSending) return
    onSend(trimmed)
    setText('')
  }

  return (
    <div className="space-y-1.5">
      {(isListening || recognizedText) && (
        <div
          data-testid="voice-preview"
          className="flex items-center justify-between rounded-lg border border-[#8B7CFF]/30 bg-[#8B7CFF]/10 px-3 py-1.5 text-xs text-[#F5F5F7]"
        >
          <span>
            {recognizedText
              ? `Recognized: "${recognizedText}"`
              : 'Listening... Speak into your microphone.'}
          </span>
          {isListening && (
            <span className="font-mono text-[10px] uppercase text-rose-400">Recording</span>
          )}
        </div>
      )}

      <form
        onSubmit={handleSubmit}
        className="flex items-center gap-2 rounded-xl border border-[#252C3A] bg-[#10131B] p-2 transition focus-within:border-[#8B7CFF]"
      >
        <button
          type="button"
          onClick={onVoiceInput}
          disabled={isSending}
          title={voiceSupported ? 'Voice input' : 'Browser speech recognition unavailable'}
          aria-label={isListening ? 'Stop voice input' : 'Start voice input'}
          className={cn(
            'flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border transition',
            isListening
              ? 'border-rose-500/40 bg-rose-500/15 text-rose-400'
              : 'border-[#252C3A] bg-[#151A24] text-[#969EAD] hover:border-[#8B7CFF] hover:text-[#F5F5F7]'
          )}
        >
          {isListening ? <MicOff className="h-4 w-4" /> : <Mic className="h-4 w-4" />}
        </button>

        <input
          type="text"
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder={placeholder}
          disabled={isSending}
          aria-label="Chat message input"
          className="w-full bg-transparent px-2 py-1.5 text-sm text-[#F5F5F7] placeholder:text-[#969EAD] focus:outline-none disabled:opacity-60"
        />

        <button
          type="submit"
          disabled={!text.trim() || isSending}
          aria-label="Send message"
          className="inline-flex h-9 shrink-0 items-center gap-1.5 rounded-lg bg-[#8B7CFF] px-3.5 text-xs font-medium text-white transition hover:bg-[#7A69F5] disabled:cursor-not-allowed disabled:opacity-40"
        >
          <Send className="h-3.5 w-3.5" />
          <span className="hidden sm:inline">Send</span>
        </button>
      </form>
    </div>
  )
}
