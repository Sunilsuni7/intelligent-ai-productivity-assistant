import { useState, useRef, useEffect } from 'react'
import { Plus, MessageSquare, Trash2, Volume2, VolumeX, Bot, Square } from 'lucide-react'
import ChatMessage from '../components/ChatMessage'
import ChatInput from '../components/ChatInput'
import ConfirmationDialog from '../components/ConfirmationDialog'
import LoadingSpinner from '../components/LoadingSpinner'
import ErrorState from '../components/ErrorState'
import { chatService } from '../services/chatService'
import { useApp } from '../context/AppContext'

const SUGGESTED_PROMPTS = [
  'Create a task for tomorrow to review PRs',
  'Remind me to attend a meeting at 10 AM',
  'Show my pending tasks',
  'Find my recently completed tasks',
]

export default function AIAssistant() {
  const {
    conversations,
    setConversations,
    activeConversationId,
    setActiveConversationId,
    refreshTasks,
    refreshReminders,
    refreshActivity,
    refreshAnalytics,
    preferences,
    setPreferences,
  } = useApp()

  const [isSending, setIsSending] = useState(false)
  const [isListening, setIsListening] = useState(false)
  const [recognizedText, setRecognizedText] = useState('')
  const [speakingMessageId, setSpeakingMessageId] = useState(null)
  const [error, setError] = useState(null)
  const [lastFailedPrompt, setLastFailedPrompt] = useState(null)
  const [pendingConfirmation, setPendingConfirmation] = useState(null)
  const messagesEndRef = useRef(null)
  const recognitionRef = useRef(null)
  const isSendingRef = useRef(false)
  const lastVoiceSubmissionRef = useRef({ text: '', ts: 0 })

  const activeConversation =
    conversations.find((c) => c.id === activeConversationId) || conversations[0]

  const speechSupported =
    typeof window !== 'undefined' &&
    Boolean(window.SpeechRecognition || window.webkitSpeechRecognition)

  const ttsSupported =
    typeof window !== 'undefined' &&
    Boolean(window.speechSynthesis && typeof window.SpeechSynthesisUtterance !== 'undefined')

  useEffect(() => {
    return () => {
      try {
        recognitionRef.current?.stop()
      } catch {
        // Ignore cleanup errors
      }
      try {
        window.speechSynthesis?.cancel()
      } catch {
        // Ignore cleanup errors
      }
    }
  }, [])

  useEffect(() => {
    let cancelled = false
    async function loadHistory() {
      try {
        const rows = await chatService.getHistory(activeConversationId)
        if (cancelled || !Array.isArray(rows) || rows.length === 0) return
        const mapped = []
        rows.forEach((row) => {
          mapped.push({
            id: `u-${row.id}`,
            role: 'user',
            content: row.user_message,
            timestamp: row.created_at,
          })
          mapped.push({
            id: `a-${row.id}`,
            role: 'assistant',
            content: row.assistant_response,
            timestamp: row.created_at,
            tool: null,
            status: 'SUCCESS',
          })
        })
        setConversations((prev) =>
          prev.map((c) => (c.id === activeConversationId ? { ...c, messages: mapped } : c))
        )
      } catch {
        // Ignore if history endpoint is unreachable on initial render
      }
    }
    loadHistory()
    return () => {
      cancelled = true
    }
  }, [activeConversationId, setConversations])

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [activeConversation?.messages?.length, isSending])

  const appendMessage = (sessionId, msg) => {
    setConversations((prev) =>
      prev.map((conv) =>
        conv.id === sessionId
          ? {
              ...conv,
              updatedAt: new Date().toISOString(),
              title:
                conv.messages.length <= 1 && msg.role === 'user'
                  ? msg.content.slice(0, 32)
                  : conv.title,
              messages: [...conv.messages, msg],
            }
          : conv
      )
    )
  }

  const stopSpeaking = () => {
    if (typeof window !== 'undefined' && window.speechSynthesis) {
      try {
        window.speechSynthesis.cancel()
      } catch {
        // Ignore TTS cancel errors
      }
    }
    setSpeakingMessageId(null)
  }

  const speakText = (text, messageId = null) => {
    if (!ttsSupported || !text) return
    try {
      window.speechSynthesis.cancel()
      const utterance = new SpeechSynthesisUtterance(text)
      utterance.rate = preferences.speechRate || 1.0
      utterance.onend = () => setSpeakingMessageId(null)
      utterance.onerror = () => setSpeakingMessageId(null)
      setSpeakingMessageId(messageId || 'active')
      window.speechSynthesis.speak(utterance)
    } catch {
      setSpeakingMessageId(null)
    }
  }

  const speakIfEnabled = (text, messageId = null) => {
    if (!preferences.voiceOutputEnabled) return
    speakText(text, messageId)
  }

  const sendToBackend = async (text, source = 'text', isRetry = false) => {
    const trimmed = (text || '').trim()
    if (!trimmed) return
    if (isSendingRef.current) return

    setError(null)
    const sessionId = activeConversation.id

    if (!isRetry) {
      appendMessage(sessionId, {
        id: `user-${Date.now()}`,
        role: 'user',
        content: trimmed,
        timestamp: new Date().toISOString(),
      })
    }

    isSendingRef.current = true
    setIsSending(true)
    try {
      const result = await chatService.sendMessage({
        message: trimmed,
        source,
        sessionId,
      })

      const assistantMsg = {
        id: `assistant-${Date.now()}`,
        role: 'assistant',
        content: result?.message || 'No response returned.',
        timestamp: new Date().toISOString(),
        tool: result?.tool || null,
        status: result?.status || (result?.success ? 'SUCCESS' : 'ERROR'),
        duration: result?.duration || null,
        data: result?.data || null,
      }

      appendMessage(sessionId, assistantMsg)
      speakIfEnabled(assistantMsg.content, assistantMsg.id)
      setLastFailedPrompt(null)

      if (result?.tool && result.tool !== 'none') {
        await Promise.allSettled([
          refreshTasks(),
          refreshReminders(),
          refreshActivity(),
          refreshAnalytics(),
        ])
      }

      if (result?.status === 'PENDING_CONFIRMATION') {
        setPendingConfirmation({
          tool: result.tool,
          message: result.message,
        })
      }
    } catch (err) {
      setLastFailedPrompt({ text: trimmed, source })
      setError(err.message || 'Failed to communicate with the FastAPI backend.')
    } finally {
      isSendingRef.current = false
      setIsSending(false)
    }
  }

  const handleConfirmPending = async (confirmed) => {
    setPendingConfirmation(null)
    await sendToBackend(confirmed ? 'yes' : 'no', 'text')
  }

  const handleVoiceInput = () => {
    if (!speechSupported) {
      setError('Web Speech Recognition is not supported in this browser. You can continue using text chat.')
      return
    }

    if (isListening && recognitionRef.current) {
      recognitionRef.current.stop()
      setIsListening(false)
      return
    }

    setError(null)
    setRecognizedText('')
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition
    const recognition = new SpeechRecognition()
    recognition.lang = 'en-US'
    recognition.interimResults = true
    recognition.maxAlternatives = 1

    let submittedFinal = false

    recognition.onresult = (event) => {
      const resultItem = event.results?.[event.results.length - 1]
      const transcript = (resultItem?.[0]?.transcript || '').trim()
      if (!transcript) return
      setRecognizedText(transcript)

      if (resultItem.isFinal && !submittedFinal) {
        const now = Date.now()
        const prev = lastVoiceSubmissionRef.current
        if (prev.text === transcript && now - prev.ts < 3000) {
          return
        }
        submittedFinal = true
        lastVoiceSubmissionRef.current = { text: transcript, ts: now }
        setIsListening(false)
        setRecognizedText('')
        try {
          recognition.stop()
        } catch {
          // Ignore stop errors
        }
        sendToBackend(transcript, 'voice')
      }
    }

    recognition.onerror = (event) => {
      setIsListening(false)
      setRecognizedText('')
      const code = event?.error
      if (code === 'not-allowed' || code === 'service-not-allowed') {
        setError('Microphone permission denied. Please allow microphone access or use text chat.')
      } else if (code === 'no-speech') {
        setError('No speech detected. Please try speaking again.')
      } else if (code === 'audio-capture') {
        setError('No microphone detected. Check your audio input device or use text chat.')
      } else {
        setError('Voice recognition failed. Please try again or use text chat.')
      }
    }

    recognition.onend = () => {
      setIsListening(false)
    }

    recognitionRef.current = recognition
    setIsListening(true)
    try {
      recognition.start()
    } catch {
      setIsListening(false)
      setError('Unable to start microphone recognition. Please use text chat.')
    }
  }

  const handleNewConversation = async () => {
    const newId = `session-${Date.now()}`
    try {
      await chatService.createSession({ id: newId, title: 'New Conversation' })
    } catch {
      // Allow local session creation even if offline
    }
    setConversations((prev) => [
      {
        id: newId,
        title: 'New Conversation',
        updatedAt: new Date().toISOString(),
        messages: [
          {
            id: `welcome-${Date.now()}`,
            role: 'assistant',
            content: 'Started a new isolated session. How can I help?',
            timestamp: new Date().toISOString(),
            tool: null,
            status: 'READY',
          },
        ],
      },
      ...prev,
    ])
    setActiveConversationId(newId)
    setError(null)
  }

  const handleClearConversation = async () => {
    try {
      await chatService.clearHistory(activeConversation.id)
    } catch (err) {
      setError(err.message || 'Failed to clear persisted conversation history.')
      return
    }
    setConversations((prev) =>
      prev.map((c) =>
        c.id === activeConversation.id
          ? {
              ...c,
              messages: [
                {
                  id: `cleared-${Date.now()}`,
                  role: 'assistant',
                  content: 'Conversation cleared. Ready for your next command.',
                  timestamp: new Date().toISOString(),
                  tool: null,
                  status: 'READY',
                },
              ],
            }
          : c
      )
    )
    setError(null)
  }

  return (
    <div className="grid h-[calc(100vh-8.5rem)] grid-cols-1 gap-4 lg:grid-cols-4">
      <div className="flex flex-col rounded-xl border border-[#252C3A] bg-[#151A24] p-4 lg:col-span-1">
        <button
          type="button"
          onClick={handleNewConversation}
          className="inline-flex w-full items-center justify-center gap-2 rounded-lg bg-[#8B7CFF] px-3 py-2 text-xs font-medium text-white transition hover:bg-[#7A69F5]"
        >
          <Plus className="h-4 w-4" />
          New Conversation
        </button>

        <div className="mt-4 flex-1 space-y-1.5 overflow-y-auto">
          <p className="px-1 text-[11px] font-medium uppercase tracking-wider text-[#969EAD]">
            Sessions
          </p>
          {conversations.map((conv) => (
            <button
              key={conv.id}
              type="button"
              onClick={() => setActiveConversationId(conv.id)}
              className={`flex w-full items-center gap-2.5 rounded-lg border px-3 py-2 text-left text-xs transition ${
                conv.id === activeConversation.id
                  ? 'border-[#8B7CFF]/40 bg-[#8B7CFF]/12 text-[#F5F5F7]'
                  : 'border-transparent text-[#969EAD] hover:bg-[#10131B] hover:text-[#F5F5F7]'
              }`}
            >
              <MessageSquare className="h-3.5 w-3.5 shrink-0" />
              <span className="truncate">{conv.title}</span>
            </button>
          ))}
        </div>
      </div>

      <div className="flex flex-col rounded-xl border border-[#252C3A] bg-[#151A24] lg:col-span-3">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#252C3A] px-5 py-3.5">
          <div className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg border border-[#8B7CFF]/30 bg-[#8B7CFF]/15 text-[#8B7CFF]">
              <Bot className="h-4 w-4" />
            </div>
            <div>
              <h2 className="text-sm font-semibold text-[#F5F5F7]">
                {activeConversation.title}
              </h2>
              <p className="font-mono text-[11px] text-[#969EAD]">
                Session: {activeConversation.id}
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            {speakingMessageId && (
              <button
                type="button"
                onClick={stopSpeaking}
                aria-label="Stop speech"
                className="inline-flex items-center gap-1.5 rounded-lg border border-rose-500/40 bg-rose-500/10 px-3 py-1.5 text-xs text-rose-300 transition hover:bg-rose-500/20"
              >
                <Square className="h-3 w-3" />
                <span>Stop Speech</span>
              </button>
            )}

            <button
              type="button"
              onClick={() =>
                setPreferences((p) => ({ ...p, voiceOutputEnabled: !p.voiceOutputEnabled }))
              }
              className="inline-flex items-center gap-1.5 rounded-lg border border-[#252C3A] bg-[#10131B] px-3 py-1.5 text-xs text-[#969EAD] transition hover:text-[#F5F5F7]"
              title="Toggle voice output"
            >
              {preferences.voiceOutputEnabled ? (
                <Volume2 className="h-3.5 w-3.5 text-[#8B7CFF]" />
              ) : (
                <VolumeX className="h-3.5 w-3.5" />
              )}
              <span>{preferences.voiceOutputEnabled ? 'TTS On' : 'TTS Off'}</span>
            </button>

            <button
              type="button"
              onClick={handleClearConversation}
              className="inline-flex items-center gap-1.5 rounded-lg border border-[#252C3A] bg-[#10131B] px-3 py-1.5 text-xs text-[#969EAD] transition hover:border-rose-500/40 hover:text-rose-400"
            >
              <Trash2 className="h-3.5 w-3.5" />
              <span>Clear</span>
            </button>
          </div>
        </div>

        <div className="flex-1 space-y-4 overflow-y-auto p-5">
          {activeConversation.messages.map((msg) => (
            <ChatMessage
              key={msg.id}
              message={msg}
              ttsSupported={ttsSupported}
              isSpeaking={speakingMessageId === msg.id}
              onPlaySpeech={speakText}
              onStopSpeech={stopSpeaking}
            />
          ))}

          {isSending && (
            <div className="flex items-center gap-2 text-xs text-[#969EAD]">
              <LoadingSpinner size="sm" label="Assistant is thinking and validating tools..." />
            </div>
          )}

          {error && (
            <ErrorState
              title="Assistant Request Failed"
              message={error}
              onRetry={() => {
                if (lastFailedPrompt) {
                  sendToBackend(lastFailedPrompt.text, lastFailedPrompt.source, true)
                } else {
                  setError(null)
                }
              }}
            />
          )}
          <div ref={messagesEndRef} />
        </div>

        <div className="space-y-3 border-t border-[#252C3A] p-4">
          <div className="flex flex-wrap gap-2">
            {SUGGESTED_PROMPTS.map((prompt) => (
              <button
                key={prompt}
                type="button"
                onClick={() => sendToBackend(prompt)}
                disabled={isSending}
                className="rounded-full border border-[#252C3A] bg-[#10131B] px-3 py-1 text-xs text-[#969EAD] transition hover:border-[#8B7CFF] hover:text-[#F5F5F7] disabled:opacity-50"
              >
                {prompt}
              </button>
            ))}
          </div>

          <ChatInput
            onSend={(text) => sendToBackend(text, 'text')}
            onVoiceInput={handleVoiceInput}
            isListening={isListening}
            isSending={isSending}
            voiceSupported={speechSupported}
            recognizedText={recognizedText}
          />
        </div>
      </div>

      <ConfirmationDialog
        isOpen={Boolean(pendingConfirmation)}
        onClose={() => handleConfirmPending(false)}
        onConfirm={() => handleConfirmPending(true)}
        variant="warning"
        title="Sensitive Action Confirmation"
        message={
          pendingConfirmation?.message ||
          'This action requires explicit user confirmation before execution.'
        }
        confirmLabel="Approve & Execute"
        cancelLabel="Cancel Action"
      />
    </div>
  )
}
