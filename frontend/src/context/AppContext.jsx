import { createContext, useContext, useEffect, useState, useCallback } from 'react'
import { useAuth } from './AuthContext'
import { setApiSessionId } from '../services/api'
import { chatService } from '../services/chatService'
import { taskService } from '../services/taskService'
import { reminderService } from '../services/reminderService'
import { memoryService } from '../services/memoryService'
import { activityService } from '../services/activityService'
import { analyticsService } from '../services/analyticsService'
import { preferenceService } from '../services/preferenceService'
import { notificationService } from '../services/notificationService'

const AppContext = createContext(null)

const INITIAL_CONVERSATION_ID = 'default'

const WELCOME_MESSAGE = {
  id: 'welcome-1',
  role: 'assistant',
  content:
    'Hello! I am your Intelligent AI Productivity Assistant. I can help you manage tasks, schedule reminders, inspect system metrics, and run safe registered tools.',
  timestamp: new Date().toISOString(),
  tool: null,
  status: 'READY',
}

function normalizeTask(t) {
  return {
    id: t.id,
    title: t.title,
    description: t.description || '',
    priority: t.priority || 'medium',
    status: t.status || 'pending',
    dueDate: t.due_date || '',
    dueTime: t.due_time || '',
    category: t.category || 'General',
    createdAt: t.created_at,
  }
}

function normalizeReminder(r) {
  return {
    id: r.id,
    title: r.title,
    date: r.reminder_date,
    time: r.reminder_time,
    recurrence: r.recurrence || 'none',
    recurrenceIntervalDays: r.recurrence_interval_days || '',
    status: r.status || 'pending',
    createdAt: r.created_at,
  }
}

function normalizePreferences(p) {
  return {
    displayName: p.display_name || 'Workspace User',
    email: p.email || 'user@assistant.local',
    role: p.role || 'Productivity Owner',
    compactMode: Boolean(p.compact_mode),
    animationsEnabled: p.animations_enabled ?? true,
    voiceInputEnabled: p.voice_input_enabled ?? true,
    voiceOutputEnabled: Boolean(p.voice_output_enabled),
    speechRate: p.speech_rate ?? 1.0,
    aiModelLabel: 'Gemini (Server-Managed)',
    confirmSensitiveActions: p.confirm_sensitive_actions ?? true,
    reminderNotifications: p.reminder_notifications ?? true,
    activityAlerts: p.activity_alerts ?? true,
  }
}

export function AppProvider({ children }) {
  const { isAuthenticated, user } = useAuth()
  const [backendStatus, setBackendStatus] = useState({
    checked: false,
    online: false,
    database: 'unknown',
    databaseDialect: 'unknown',
    geminiConfigured: false,
  })

  const [conversations, setConversations] = useState([
    {
      id: INITIAL_CONVERSATION_ID,
      title: 'General Workspace',
      updatedAt: new Date().toISOString(),
      messages: [WELCOME_MESSAGE],
    },
  ])
  const [activeConversationId, setActiveConversationIdState] = useState(INITIAL_CONVERSATION_ID)

  const [tasks, setTasks] = useState([])
  const [reminders, setReminders] = useState([])
  const [memories, setMemories] = useState([])
  const [activityLogs, setActivityLogs] = useState([])
  const [analyticsOverview, setAnalyticsOverview] = useState(null)
  const [productivitySeries, setProductivitySeries] = useState([])
  const [notifications, setNotifications] = useState([])
  const [unreadCount, setUnreadCount] = useState(0)
  const [dataLoading, setDataLoading] = useState(false)
  const [dataError, setDataError] = useState(null)

  const [preferences, setPreferences] = useState({
    displayName: 'Workspace User',
    email: 'user@assistant.local',
    role: 'Productivity Owner',
    compactMode: false,
    animationsEnabled: true,
    voiceInputEnabled: true,
    voiceOutputEnabled: false,
    speechRate: 1.0,
    aiModelLabel: 'Gemini (Server-Managed)',
    confirmSensitiveActions: true,
    reminderNotifications: true,
    activityAlerts: true,
  })

  const setActiveConversationId = useCallback((id) => {
    setApiSessionId(id)
    setActiveConversationIdState(id)
  }, [])

  const refreshHealth = useCallback(async () => {
    try {
      const health = await chatService.checkHealth()
      setBackendStatus({
        checked: true,
        online: health?.status === 'ok',
        database: health?.database || 'ok',
        databaseDialect: health?.database_dialect || 'sqlite',
        geminiConfigured: Boolean(health?.gemini_configured),
      })
    } catch {
      setBackendStatus({
        checked: true,
        online: false,
        database: 'unreachable',
        databaseDialect: 'unknown',
        geminiConfigured: false,
      })
    }
  }, [])

  const refreshTasks = useCallback(async () => {
    const data = await taskService.list()
    setTasks(Array.isArray(data) ? data.map(normalizeTask) : [])
  }, [])

  const refreshReminders = useCallback(async () => {
    const data = await reminderService.list()
    setReminders(Array.isArray(data) ? data.map(normalizeReminder) : [])
  }, [])

  const refreshMemories = useCallback(async () => {
    const data = await memoryService.list()
    setMemories(
      Array.isArray(data)
        ? data.map((m) => ({
            id: m.id,
            content: m.content,
            category: m.category || 'preference',
            importance: m.importance || 'medium',
            createdAt: m.created_at,
          }))
        : []
    )
  }, [])

  const refreshActivity = useCallback(async () => {
    const data = await activityService.list()
    setActivityLogs(
      Array.isArray(data)
        ? data.map((a) => ({
            id: a.id,
            timestamp: a.timestamp,
            tool: a.tool_name,
            status: a.status,
            duration: a.duration_ms != null ? `${a.duration_ms} ms` : '—',
            prompt: a.arguments || '',
            error: a.error,
          }))
        : []
    )
  }, [])

  const refreshAnalytics = useCallback(async () => {
    const [overview, prod] = await Promise.all([
      analyticsService.getOverview(),
      analyticsService.getProductivity(),
    ])
    setAnalyticsOverview(overview)
    setProductivitySeries(prod?.series || [])
  }, [])

  const refreshPreferences = useCallback(async () => {
    const pref = await preferenceService.get()
    if (pref) {
      setPreferences(normalizePreferences(pref))
    }
  }, [])

  const refreshNotifications = useCallback(async () => {
    try {
      const data = await notificationService.list()
      setNotifications(data?.notifications || [])
      setUnreadCount(data?.unread_count || 0)
    } catch {
      // Keep existing notifications on transient failure
    }
  }, [])

  const markNotificationRead = useCallback(async (id) => {
    await notificationService.markRead(id)
    await refreshNotifications()
  }, [refreshNotifications])

  const markAllNotificationsRead = useCallback(async () => {
    await notificationService.markAllRead()
    await refreshNotifications()
  }, [refreshNotifications])

  const dismissNotification = useCallback(async (id) => {
    await notificationService.dismiss(id)
    await refreshNotifications()
  }, [refreshNotifications])

  const refreshAll = useCallback(async () => {
    setDataLoading(true)
    setDataError(null)
    try {
      await Promise.all([
        refreshHealth(),
        refreshTasks(),
        refreshReminders(),
        refreshMemories(),
        refreshActivity(),
        refreshAnalytics(),
        refreshPreferences(),
        refreshNotifications(),
      ])
    } catch (err) {
      setDataError(err?.message || 'Unable to load workspace data from backend.')
    } finally {
      setDataLoading(false)
    }
  }, [
    refreshHealth,
    refreshTasks,
    refreshReminders,
    refreshMemories,
    refreshActivity,
    refreshAnalytics,
    refreshPreferences,
    refreshNotifications,
  ])

  useEffect(() => {
    setApiSessionId(activeConversationId)
    refreshHealth()
    if (isAuthenticated) {
      refreshAll()
    } else {
      setTasks([])
      setReminders([])
      setMemories([])
      setActivityLogs([])
      setAnalyticsOverview(null)
      setProductivitySeries([])
    }
  }, [activeConversationId, isAuthenticated, user?.id, refreshAll, refreshHealth])

  const value = {
    backendStatus,
    refreshHealth,
    dataLoading,
    dataError,
    refreshAll,
    refreshTasks,
    refreshReminders,
    refreshMemories,
    refreshActivity,
    refreshAnalytics,
    refreshPreferences,
    conversations,
    setConversations,
    activeConversationId,
    setActiveConversationId,
    tasks,
    setTasks,
    reminders,
    setReminders,
    memories,
    setMemories,
    activityLogs,
    analyticsOverview,
    productivitySeries,
    notifications,
    unreadCount,
    refreshNotifications,
    markNotificationRead,
    markAllNotificationsRead,
    dismissNotification,
    preferences,
    setPreferences,
  }

  return <AppContext.Provider value={value}>{children}</AppContext.Provider>
}

export function useApp() {
  const ctx = useContext(AppContext)
  if (!ctx) {
    throw new Error('useApp must be used inside AppProvider')
  }
  return ctx
}
